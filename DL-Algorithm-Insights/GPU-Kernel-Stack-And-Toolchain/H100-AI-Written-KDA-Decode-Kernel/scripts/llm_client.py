"""Call a model through an OpenAI Responses API endpoint (streaming).

Configuration comes from environment variables; the key stays in memory and is never printed or written:
  KDA_LLM_URL         full URL of the Responses endpoint, for example
                      https://<resource>.openai.azure.com/openai/v1/responses or https://api.openai.com/v1/responses
  KDA_LLM_KEY         the key
  KDA_LLM_KEY_HEADER  header that carries the key (default api-key); for api.openai.com use Authorization
                      and set KDA_LLM_KEY to "Bearer <key>"
The model or deployment name is the `name` argument (scripts/agent_loop.py passes KDA_LLM_MODEL).
"""
import json
import os
import time
import urllib.error
import urllib.request


def _endpoint(name):
    try:
        return os.environ["KDA_LLM_URL"], name, os.environ["KDA_LLM_KEY"]
    except KeyError as e:
        raise KeyError(f"environment variable {e.args[0]} is not set") from None


def call(name, instructions, messages, effort="high", max_output_tokens=64000, timeout=1200):
    """messages: list of {"role": "user"|"assistant", "content": str}. Returns dict(text, usage, model, seconds)."""
    url, model, key = _endpoint(name)
    body = {
        "model": model,
        "instructions": instructions,
        "input": [{"role": m["role"], "content": m["content"]} for m in messages],
        "reasoning": {"effort": effort},
        "max_output_tokens": max_output_tokens,
        "stream": True,
    }
    req = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json", os.environ.get("KDA_LLM_KEY_HEADER", "api-key"): key},
    )
    t0 = time.time()
    parts, usage, resp_model, status = [], None, None, None
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            for raw in r:
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if not data or data == "[DONE]":
                    continue
                ev = json.loads(data)
                t = ev.get("type", "")
                if t == "response.output_text.delta":
                    parts.append(ev.get("delta", ""))
                elif t in ("response.completed", "response.incomplete"):
                    resp = ev.get("response", {})
                    usage, resp_model, status = resp.get("usage"), resp.get("model"), resp.get("status")
                elif t in ("response.failed", "error"):
                    raise RuntimeError(f"model stream error: {json.dumps(ev)[:800]}")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:800]}") from None
    return {"text": "".join(parts), "usage": usage, "model": resp_model, "status": status,
            "seconds": round(time.time() - t0, 1), "endpoint_name": name}


if __name__ == "__main__":
    import sys
    for n in sys.argv[1:]:
        try:
            r = call(n, "Answer in one word.", [{"role": "user", "content": "Reply with the word OK."}],
                     effort="low", max_output_tokens=400, timeout=300)
            print(json.dumps({"name": n, "text": r["text"][:40], "model": r["model"], "status": r["status"],
                              "seconds": r["seconds"], "usage": r["usage"]}, ensure_ascii=False))
        except Exception as e:  # probe: report and continue with the next name
            print(json.dumps({"name": n, "error": str(e)[:400]}, ensure_ascii=False))
