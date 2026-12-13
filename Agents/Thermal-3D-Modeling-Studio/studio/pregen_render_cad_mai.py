"""渲染图 vs CAD for the MAI render: the STEP outline and edges fitted onto render_cache/<id>/render_mai.png by
pregen_render_cad.run() (imported, unchanged), stored next to the gpt-image ones as cad_lines_mai.png + cad_overlay_mai.json.
    python pregen_render_cad_mai.py [ids...] [--gl swiftshader]   # swiftshader = CPU WebGL, same IoU as the GPU path (2026-11-19)
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

import pregen_render_cad as prc

RC = prc.RC


def serve(route):
    path = route.request.url[len(prc.HOST):].split("?")[0]
    if path == "/page.html":
        return route.fulfill(body=prc.PAGE, content_type="text/html")
    f = prc.BASE / path.lstrip("/") if path.startswith("/static/") else prc.CC / path[len("/cad/"):] if path.startswith("/cad/") else None
    if f is None or not f.is_file():
        return route.fulfill(status=404, body="")
    ctype = "text/javascript" if f.suffix in (".js", ".mjs") else "model/gltf-binary" if f.suffix == ".glb" else "application/octet-stream"
    return route.fulfill(status=200, body=f.read_bytes(), content_type=ctype)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--gl", choices=("gpu", "swiftshader"), default="gpu")
    a = ap.parse_args()
    ids = a.ids or sorted(p.name for p in RC.iterdir() if p.is_dir() and not p.name.startswith(".") and (p / "render_mai.png").is_file()
                          and (p / "snapshot.png").is_file() and (prc.CC / p.name / "model.glb").is_file())
    args = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"] if a.gl == "swiftshader" else []
    failed = []
    with tempfile.TemporaryDirectory(prefix="render-cad-mai-") as tmp, sync_playwright() as p:
        prc.RC = Path(tmp)   # run() reads <RC>/<id>/{snapshot,render}.png and writes its two outputs there
        browser = p.chromium.launch(channel="msedge", headless=True, args=args)
        page = browser.new_page()
        page.route(f"{prc.HOST}/**", serve)
        page.goto(f"{prc.HOST}/page.html")
        page.wait_for_function("window.ready === true")
        for sid in ids:
            try:
                work = Path(tmp) / sid
                work.mkdir()
                shutil.copyfile(RC / sid / "snapshot.png", work / "snapshot.png")
                shutil.copyfile(RC / sid / "render_mai.png", work / "render.png")
                row = prc.run(sid, page, None)
                info = json.loads((work / "cad_overlay.json").read_text(encoding="utf-8"))
                info.update(render_file="render_mai.png", webgl=a.gl)
                prc.write(RC / sid / "cad_lines_mai.png", (work / "cad_lines.png").read_bytes())
                prc.write(RC / sid / "cad_overlay_mai.json", json.dumps(info, ensure_ascii=False, indent=1).encode("utf-8"))
                print(json.dumps(row, ensure_ascii=False), flush=True)
            except Exception as e:  # noqa: BLE001 — report and continue with the other scenarios
                failed.append(sid)
                print(json.dumps({"id": sid, "error": f"{type(e).__name__}: {str(e)[:300]}"}, ensure_ascii=False), flush=True)
        browser.close()
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
