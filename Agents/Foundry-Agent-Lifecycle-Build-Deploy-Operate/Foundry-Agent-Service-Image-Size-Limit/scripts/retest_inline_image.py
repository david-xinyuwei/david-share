#!/usr/bin/env python3
"""Retest of the inline base64 image limit (first run 2026-12-09).

Sends the images of scripts/test_agent_service_image.py (same generator, prompt, model and Responses API
payload, detail=auto) to the project endpoint and to the Azure OpenAI endpoint of one Foundry resource.
Authentication: FOUNDRY_KEY / AOAI_KEY as api-key headers when both are set; otherwise a Microsoft Entra
token from `az account get-access-token` (resource https://ai.azure.com for the project endpoint,
https://cognitiveservices.azure.com for the Azure OpenAI endpoint), for resources with local auth disabled.
Tokens and keys are never printed.

Usage:
  export AGENT_SVC_BASE=https://<resource>.services.ai.azure.com/api/projects/<project>
  export AOAI_BASE=https://<resource>.openai.azure.com
  python scripts/retest_inline_image.py [results.json]
"""
import base64
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
# Image sizes of the 2026-04-16 table (KB) plus two targets whose request body lands near 64 KB
TARGETS = [3, 22, 45, 50, 109, 196, 319, 566, 963, 1042, 1995]

spec = importlib.util.spec_from_file_location("original_test", HERE / "test_agent_service_image.py")
orig = importlib.util.module_from_spec(spec)
spec.loader.exec_module(orig)

ENDPOINTS = [
    ("Project endpoint", f"{orig.AGENT_SVC_BASE}/openai/v1/responses", "FOUNDRY_KEY", "https://ai.azure.com"),
    ("Azure OpenAI endpoint", f"{orig.AOAI_BASE}/openai/v1/responses", "AOAI_KEY", "https://cognitiveservices.azure.com"),
]


def auth_header(key_var, resource):
    key = os.environ.get(key_var, "").strip()
    if key:
        return {"api-key": key}
    az = shutil.which("az")
    if not az:
        raise SystemExit(f"Set {key_var}, or install Azure CLI and run az login")
    r = subprocess.run([az, "account", "get-access-token", "--resource", resource, "--query", "accessToken", "-o", "tsv"],
                       capture_output=True, text=True, timeout=180)
    if r.returncode != 0 or not r.stdout.strip():
        raise SystemExit(f"az account get-access-token --resource {resource} failed: {r.stderr.strip()[-300:]}")
    return {"Authorization": f"Bearer {r.stdout.strip()}"}


def call(url, auth, image_bytes, detail="auto"):
    b64 = base64.b64encode(image_bytes).decode()
    payload = {"model": orig.MODEL, "input": [{"role": "user", "content": [
        {"type": "input_text", "text": orig.PROMPT},
        {"type": "input_image", "image_url": f"data:image/jpeg;base64,{b64}", "detail": detail}]}],
        "max_output_tokens": 50}
    body = json.dumps(payload).encode()
    rec = {"image_bytes": len(image_bytes), "b64_bytes": len(b64), "body_bytes": len(body), "detail": detail}
    req = Request(url, data=body, method="POST", headers={"Content-Type": "application/json", **auth})
    t0 = time.time()
    try:
        with urlopen(req, timeout=120) as resp:
            res = json.loads(resp.read().decode())
            text = next((c.get("text", "") for o in res.get("output", []) for c in o.get("content", [])
                         if c.get("type") == "output_text"), "")
            rec.update(status="PASS", http=resp.status, output=text[:80], input_tokens=res.get("usage", {}).get("input_tokens"))
    except HTTPError as e:
        rec.update(status="FAIL", http=e.code, error=e.read().decode("utf-8", "replace")[:300])
    except Exception as e:  # network errors are recorded, not retried
        rec.update(status="ERROR", error=str(e)[:300])
    rec["elapsed_s"] = round(time.time() - t0, 2)
    return rec


def main():
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    auth = {name: auth_header(key_var, resource) for name, _, key_var, resource in ENDPOINTS}
    mode = "api-key" if all("api-key" in a for a in auth.values()) else "Microsoft Entra token"
    print(f"retest_inline_image.py started {started} model={orig.MODEL} auth={mode} detail=auto")
    images = {kb: orig.generate_test_image(kb)[0] for kb in TARGETS}
    rows = []
    for kb in TARGETS:
        for name, url, _, _ in ENDPOINTS:
            r = call(url, auth[name], images[kb])
            r.update(target_kb=kb, endpoint=name)
            rows.append(r)
            print(f"{kb:>5} KB target | img {r['image_bytes'] / 1024:7.1f} KB | body {r['body_bytes'] / 1024:7.1f} KB | "
                  f"{name:<22} | {r['status']} {r.get('http', '')} | {r['elapsed_s']:5.2f} s | {(r.get('output') or r.get('error', ''))[:60]}")
    summary = {name: f"{sum(1 for r in rows if r['endpoint'] == name and r['status'] == 'PASS')}/"
                     f"{sum(1 for r in rows if r['endpoint'] == name)}" for name, _, _, _ in ENDPOINTS}
    finished = datetime.now(timezone.utc).isoformat(timespec="seconds")
    print(f"finished {finished} SUMMARY {json.dumps(summary)}")
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(json.dumps({"started_utc": started, "finished_utc": finished, "model": orig.MODEL,
                                                 "auth": mode, "summary_pass": summary, "rows": rows}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
