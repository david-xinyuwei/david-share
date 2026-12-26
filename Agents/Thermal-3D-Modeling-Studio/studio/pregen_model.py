"""Saved examples made by the model alone: the web 3D scene of a card, then the STEP solid of that scene.

The calls are the ones the page makes (app.run_generation, app.run_cad: same prompts, limits, static check and repair rounds), so
a saved example is what a visitor gets with the same model and reasoning effort. Nothing is edited afterwards: an example that
fails a check is generated again as a whole. cad_cache/<id>/meta.json records the model, the effort, the attempts, the time and
the tokens of every call; the page shows them. The script and that record also go to cad_saved/, from which pregen_cad.py builds the
same solid where cad_cache/ is missing.

    python pregen_model.py --effort xhigh --jobs 4 coldplate mchx     # cache/<id>.json + cad_cache/<id>/
    python pregen_model.py --effort xhigh --solid-only coldplate      # keep the saved scene, make its solid again
"""
from __future__ import annotations

import argparse
import asyncio
import contextvars
import json
import shutil
import sys
import tempfile
from pathlib import Path

import app as studio
import pregen
from pregen_cad import ARTEFACTS, replace_dir, save_script
from scenarios import SCENARIOS

calls: contextvars.ContextVar[list] = contextvars.ContextVar("calls")
model_call = studio.cad_model_call
START_GAP_S = 12   # Azure counts max_output_tokens (64000) against the per-minute quota when a call starts


async def recorded_call(messages, effort=None, conn=None):
    raw, meta = await model_call(messages, effort, conn)
    calls.get().append({k: meta.get(k) for k in ("completion_id", "reasoning_effort", "usage")})
    return raw, meta


async def solid(s: dict, effort: str | None) -> bool:
    card = json.loads(studio.cache_path(s["id"]).read_text(encoding="utf-8"))
    body = studio.CadBody(scenario_id=s["id"], prompt=card["prompt"], summary=card["summary"], html=card["html"],
                          request_id=card.get("request_id"), reasoning_effort=effort,
                          image=pregen.sample_image_data_url(s["sample_image"]) if s.get("sample_image") else None)
    calls.set([])
    done = None
    async for block in studio.run_cad(body):
        event, data = block.split("\n", 1)
        event, data = event.removeprefix("event: "), json.loads(data.removeprefix("data: "))
        if event in ("attempt_failed", "error"):
            print(f"[{s['id']}] solid {event}: {(data.get('error') or data.get('message') or '')[-300:]!r}", flush=True)
        if event == "done":
            done = data
    if not done:
        return False
    job = studio.CAD_DIR / done["job_id"]
    meta = json.loads((job / "meta.json").read_text(encoding="utf-8"))
    meta |= {k: done[k] for k in ("summary", "model", "actual_model", "reasoning_effort", "effort_lowered_from", "latency_s")}
    meta["model_calls"] = calls.get()
    studio.CAD_CACHE_DIR.mkdir(exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{s['id']}-", dir=studio.CAD_CACHE_DIR))
    for name in ARTEFACTS:
        shutil.copyfile(job / name, staging / name)
    (staging / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    staging.chmod(0o755)
    replace_dir(staging, studio.CAD_CACHE_DIR / s["id"])
    save_script(s["id"], "zh", (job / "model.py").read_text(encoding="utf-8"), meta)
    print(f"[{s['id']}] solid OK  {done['latency_s']}s  attempts={done['attempts']}  parts={len(done['parts'])}", flush=True)
    return True


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="+")
    ap.add_argument("--effort", choices=studio.REASONING_EFFORTS, default=None, help="reasoning effort (default: server setting)")
    ap.add_argument("--jobs", type=int, default=2, help="cards made at the same time (set MAX_CONCURRENT_CAD / _GENERATIONS to match)")
    ap.add_argument("--solid-only", action="store_true", help="keep cache/<id>.json and make only the solid")
    args = ap.parse_args()
    cards = {s["id"]: s for s in SCENARIOS}
    unknown = [i for i in args.ids if i not in cards]
    if unknown:
        ap.error(f"unknown card: {unknown}")
    studio.cad_model_call = recorded_call
    gate = asyncio.Semaphore(args.jobs)

    async def one(n: int, s: dict) -> bool:
        async with gate:
            await asyncio.sleep(START_GAP_S * (n % args.jobs))
            return (args.solid_only or await pregen.pregen_one(s, effort=args.effort)) and await solid(s, args.effort)

    results = await asyncio.gather(*(one(n, cards[i]) for n, i in enumerate(args.ids)))
    failed = [i for i, ok in zip(args.ids, results) if not ok]
    print("done. failed:", failed or "none", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
