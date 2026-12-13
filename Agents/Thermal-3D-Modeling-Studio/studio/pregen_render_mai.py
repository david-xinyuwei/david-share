"""Pre-generate the MAI render (轨 C on MAI_RENDER_MODEL) of each scenario next to its gpt-image one, from the same input.

The inputs are the ones the gpt-image preset was made from: render_cache/<id>/snapshot.png and meta.json `prompt_used` / `size`.
The call is app.mai_render_edit() with width × height = that size, i.e. the request /api/render/mai sends. Output:
render_cache/<id>/render_mai.png + render_mai.json; the gpt-image files are only read.
    python pregen_render_mai.py [ids...] [--force]          # needs MAI_ENDPOINT + MAI_RENDER_MODEL (+ az login or MAI_API_KEY)
    python pregen_render_mai.py --from-dir <dir> [ids...]   # install <dir>/<id>.png + <id>.json made earlier with that same request
Then run `pregen_render_cad_mai.py` for the STEP lines on the MAI render.
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import hashlib
import json
import os
import stat
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import app

RC = app.RENDER_CACHE_DIR


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write(path: Path, data: bytes) -> None:
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_bytes(data)
    if path.exists():
        os.chmod(path, stat.S_IWRITE)   # OneDrive may mark synced files read-only; os.replace then fails on Windows
    os.replace(tmp, path)


def usage_of(raw: dict | None) -> dict | None:
    """MAI usage in the gpt-image shape the UI reads (the same normalisation as app.mai_render_edit)."""
    if not isinstance(raw, dict):
        return raw
    if "total_tokens" in raw:
        return raw
    inp = int(raw.get("num_input_text_tokens", 0) or 0) + int(raw.get("num_input_image_tokens", 0) or 0)
    out = int(raw.get("num_output_tokens", 0) or 0)
    return {**raw, "input_tokens": inp, "output_tokens": out, "total_tokens": inp + out}


def save(out: Path, sid: str, gpt: dict, png: bytes, snapshot: bytes, rec: dict) -> dict:
    meta = {"render_id": rec.get("render_id"), "prompt_used": gpt["prompt_used"], "revised_prompt": rec.get("revised_prompt"),
            "style": gpt.get("style"), "base": "snapshot", "instruction": "", "size": gpt["size"], "quality": None, "provider": "mai",
            "model": rec["model"], "usage": usage_of(rec.get("usage")), "latency_s": rec.get("latency_s"), "created_at": rec.get("created_at"),
            "scenario_id": sid, "origin": rec["origin"], "snapshot_sha256": sha256(snapshot), "render_sha256": sha256(png),
            "saved_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    d = out / sid
    d.mkdir(parents=True, exist_ok=True)
    write(d / "render_mai.png", png)   # the PNG first: the server lists a scenario only when render_mai.json exists too
    write(d / "render_mai.json", json.dumps(meta, ensure_ascii=False, indent=1).encode("utf-8"))
    return meta


def from_dir(src: Path, sid: str, gpt: dict, snapshot: bytes) -> tuple[bytes, dict]:
    """A render made earlier outside the app: accepted only if its record proves the same snapshot, prompt, model and size."""
    rec = json.loads((src / f"{sid}.json").read_text(encoding="utf-8"))
    png = (src / f"{sid}.png").read_bytes()
    fields = (rec.get("request") or {}).get("fields") or {}
    w, h = gpt["size"].split("x")
    checks = {"snapshot": rec.get("snapshot_sha256") == sha256(snapshot),
              "prompt": rec.get("prompt_sha256") == sha256(gpt["prompt_used"].encode("utf-8")),
              "model": fields.get("model") == rec.get("deployment") == app.MAI_RENDER_MODEL,
              "size": (fields.get("width"), fields.get("height")) == (w, h), "web_grounding": fields.get("web_grounding") == "false",
              "png": png.startswith(b"\x89PNG") and rec.get("returned_format") == "PNG" and rec.get("returned_sha256") == sha256(png)}
    if not all(checks.values()):
        raise ValueError(f"record does not match this scenario's input: {[k for k, ok in checks.items() if not ok]}")
    return png, {"model": rec["deployment"], "usage": rec.get("usage"), "latency_s": rec.get("latency_s"), "created_at": rec.get("created_at"),
                 "revised_prompt": rec.get("revised_prompt"),
                 "origin": f"MAI /mai/v1/images/edits call made by {src.parent.name}/{src.name} (gen_mai.py) with this snapshot.png and "
                           "prompt_used: the request /api/render/mai sends"}


async def generate(sid: str, gpt: dict, snapshot: bytes) -> tuple[bytes, dict]:
    w, h = (int(v) for v in gpt["size"].split("x"))
    for attempt in range(4):
        t0 = time.time()
        try:
            b64, usage, revised = await app.mai_render_edit(gpt["prompt_used"], snapshot, w, h)
            break
        except RuntimeError as e:
            if attempt == 3 or "429" not in str(e):
                raise
            print(json.dumps({"id": sid, "retry_after_s": 65, "error": str(e)[:160]}), flush=True)
            await asyncio.sleep(65)   # the deployment allows 2 requests per minute
    return base64.b64decode(b64), {"render_id": uuid4().hex[:12], "model": app.MAI_RENDER_MODEL, "usage": usage, "revised_prompt": revised,
                                   "latency_s": round(time.time() - t0, 1), "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                   "origin": "app.mai_render_edit() called by pregen_render_mai.py with this snapshot.png and prompt_used: "
                                             "the request /api/render/mai sends"}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--from-dir", type=Path)
    ap.add_argument("--out", type=Path, default=RC, help="where render_mai.* go (default: render_cache/)")
    a = ap.parse_args()
    if not app.MAI_RENDER_MODEL or (not a.from_dir and not app.mai_render_enabled()):
        raise SystemExit("set MAI_RENDER_MODEL (and MAI_ENDPOINT to generate)")
    ids = a.ids or app.render_cached_ids()
    failed = []
    for sid in ids:
        d = RC / sid
        if not a.force and (a.out / sid / "render_mai.json").is_file():
            print(json.dumps({"id": sid, "skip": "exists"}), flush=True)
            continue
        try:
            gpt = json.loads((d / "meta.json").read_text(encoding="utf-8"))
            snapshot = (d / "snapshot.png").read_bytes()
            png, rec = from_dir(a.from_dir, sid, gpt, snapshot) if a.from_dir else asyncio.run(generate(sid, gpt, snapshot))
            meta = save(a.out, sid, gpt, png, snapshot, rec)
            print(json.dumps({"id": sid, "ok": True, "model": meta["model"], "size": meta["size"], "latency_s": meta["latency_s"],
                              "render_sha256": meta["render_sha256"][:16]}, ensure_ascii=False), flush=True)
        except Exception as e:  # noqa: BLE001 — record and continue with the other scenarios
            failed.append(sid)
            print(json.dumps({"id": sid, "ok": False, "error": f"{type(e).__name__}: {str(e)[:300]}"}, ensure_ascii=False), flush=True)
    print(json.dumps({"done": len(ids) - len(failed), "failed": failed}), flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
