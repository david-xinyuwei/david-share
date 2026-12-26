"""Pre-generate the other 轨 C styles (展会灯光 / 爆炸图海报 / 剖切示意 / 装车·装机场景) of each scenario next to its studio preset.

The input is the studio preset's own request: render_cache/<id>/snapshot.png with meta.json `summary_sent` / `size` / `quality`,
only `style` changed. Before any call, render_prompt() of that rebuilt request with style=studio must equal the stored `prompt_used`,
so the rebuilt request is the one the studio preset was made from. The call is app.run_render(), the function behind POST /api/render,
so each image is one gpt-image edit made the way a live click with that style makes it. Output: render_cache/<id>/render_<style>.png +
render_<style>.json; the studio files are only read.
    python pregen_render_styles.py [ids...] [--styles exhibition,installed] [--force]   # needs AOAI_ENDPOINT + AOAI_IMAGE_DEPLOYMENT (+ az login)
    python pregen_render_styles.py coldplate --styles section,exploded --force --snapshot <png> --view "<what it shows>"
--snapshot replaces the studio snapshot.png as the input image (one id only), e.g. the solid with its cover hidden, so a section or
exploded picture is drawn from channels the model can see instead of from the summary text.
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import hashlib
import json
import os
import re
import stat
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import app

RC = app.RENDER_CACHE_DIR
STYLES = tuple(s for s in app.RENDER_STYLES if s != "studio")
DROP = ("image", "ok", "source", "key_source", "endpoint_host")   # as pregen_render.py: the image is a file, the rest is per-request plumbing


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write(path: Path, data: bytes) -> None:
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_bytes(data)
    if path.exists():
        os.chmod(path, stat.S_IWRITE)   # OneDrive may mark synced files read-only; os.replace then fails on Windows
    os.replace(tmp, path)


def studio_request(sid: str) -> tuple[dict, bytes, app.RenderBody]:
    """The studio preset's request rebuilt from its files, checked against the stored snapshot hash and prompt."""
    d = RC / sid
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    snapshot = (d / "snapshot.png").read_bytes()
    if sha256(snapshot) != meta.get("snapshot_sha256"):
        raise ValueError("snapshot.png does not match meta.json snapshot_sha256")
    body = app.RenderBody(scenario_id=sid, summary=meta.get("summary_sent") or "", base="snapshot", style="studio", instruction="",
                          image="data:image/png;base64," + base64.b64encode(snapshot).decode(), size=meta["size"], quality=meta["quality"],
                          lang="zh")
    # Every stored line must come back; render_prompt() may have gained rules since (2026-12-14: the repeated-features line).
    rebuilt = app.render_prompt(body).split("\n")
    if missing := [line for line in (meta.get("prompt_used") or "").split("\n") if line not in rebuilt]:
        raise ValueError(f"the rebuilt studio request lacks {len(missing)} line(s) of the stored prompt_used: {missing[0][:80]}")
    return meta, snapshot, body


async def render_once(body: app.RenderBody) -> dict:
    events: dict[str, dict] = {}
    async for chunk in app.run_render(body):
        m = re.match(r"event: (\w+)\ndata: (.*)\n\n", chunk, re.S)
        if m:
            events[m.group(1)] = json.loads(m.group(2))
    if "done" in events:
        return events["done"]
    raise RuntimeError((events.get("error") or {}).get("message", "stream ended without a result"))


async def generate(body: app.RenderBody, sid: str, style: str) -> dict:
    for attempt in range(4):
        try:
            return await render_once(body)
        except RuntimeError as e:
            if attempt == 3 or not re.search(r"429|rate.?limit", str(e), re.I):
                raise
            print(json.dumps({"id": sid, "style": style, "retry_after_s": 65, "error": str(e)[:160]}, ensure_ascii=False), flush=True)
            await asyncio.sleep(65)   # the image deployment allows 2 requests per minute
    raise AssertionError("unreachable")


def save(sid: str, style: str, done: dict, studio: dict, snapshot: bytes, view: str | None = None) -> dict:
    png = base64.b64decode(done["image"].split(",", 1)[1], validate=True)
    if not png.startswith(b"\x89PNG"):
        raise ValueError("the image model did not return a PNG")
    meta = {k: v for k, v in done.items() if k not in DROP}
    meta.update({"scenario_id": sid, "origin": "app.run_render() (POST /api/render) called by pregen_render_styles.py with the studio preset's "
                                               + ("summary and the --snapshot image" if view else "snapshot.png and summary") + ", style changed",
                 "view": view or studio.get("view"), "summary_sent": studio.get("summary_sent"), "studio_render_id": studio.get("render_id"),
                 "snapshot_sha256": sha256(snapshot), "render_sha256": sha256(png), "saved_at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    d = RC / sid
    write(d / f"render_{style}.png", png)   # the PNG first: the server offers a style only when its JSON exists too
    write(d / f"render_{style}.json", json.dumps(meta, ensure_ascii=False, indent=1).encode("utf-8"))
    return meta


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--styles", default=",".join(STYLES))
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--fresh-search", action="store_true", help="installed: search the web again instead of reusing the preset's result")
    ap.add_argument("--snapshot", type=Path, help="input PNG instead of the studio snapshot.png (one id only)")
    ap.add_argument("--view", default="", help="what --snapshot shows; stored as the JSON's view")
    a = ap.parse_args()
    shot = a.snapshot.read_bytes() if a.snapshot else None
    if shot is not None and (len(a.ids) != 1 or not a.view or not shot.startswith(b"\x89PNG")):
        raise SystemExit("--snapshot needs exactly one id, a PNG file and --view")
    if a.fresh_search:
        app.preset_web_context = lambda *_args, **_kw: None
    styles = [s for s in a.styles.split(",") if s]
    if bad := [s for s in styles if s not in STYLES]:
        raise SystemExit(f"unknown style(s): {bad}; choose from {STYLES}")
    if not (app.AOAI_ENDPOINT and app.AOAI_IMAGE_DEPLOYMENT):
        raise SystemExit("set AOAI_ENDPOINT and AOAI_IMAGE_DEPLOYMENT")
    ids = a.ids or app.render_cached_ids()
    print(json.dumps({"ids": ids, "styles": styles, "image_deployment": app.AOAI_IMAGE_DEPLOYMENT,
                      "endpoint_host": app.AOAI_ENDPOINT.split("//", 1)[-1]}), flush=True)
    failed = []
    for sid in ids:
        for style in styles:
            if app.render_style_off(sid, style):
                print(json.dumps({"id": sid, "style": style, "skip": "style off for this card"}), flush=True)
                continue
            if not a.force and (RC / sid / f"render_{style}.json").is_file():
                print(json.dumps({"id": sid, "style": style, "skip": "exists"}), flush=True)
                continue
            t0 = time.time()
            try:
                studio, snapshot, body = studio_request(sid)
                if shot is not None:
                    snapshot = shot
                    body = body.model_copy(update={"image": "data:image/png;base64," + base64.b64encode(shot).decode()})
                done = asyncio.run(generate(body.model_copy(update={"style": style}), sid, style))
                meta = save(sid, style, done, studio, snapshot, a.view if shot is not None else None)
                print(json.dumps({"id": sid, "style": style, "ok": True, "t_s": round(time.time() - t0, 1), "latency_s": meta.get("latency_s"),
                                  "model": meta.get("model"), "size": meta.get("size"), "quality": meta.get("quality"),
                                  "out_tokens": (meta.get("usage") or {}).get("output_tokens"), "render_sha256": meta["render_sha256"][:16]},
                                 ensure_ascii=False), flush=True)
            except Exception as e:  # noqa: BLE001 — record and continue with the others
                failed.append(f"{sid}:{style}")
                print(json.dumps({"id": sid, "style": style, "ok": False, "t_s": round(time.time() - t0, 1),
                                  "error": f"{type(e).__name__}: {str(e)[:300]}"}, ensure_ascii=False), flush=True)
    print(json.dumps({"failed": failed}), flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
