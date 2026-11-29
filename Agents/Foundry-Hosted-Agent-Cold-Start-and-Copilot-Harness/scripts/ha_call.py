"""One streaming call to a hosted agent's Responses endpoint, timed from the client.

Shared by measure_cold.py, measure_latency_headers.py, resume_test.py and harness_measure.py.
Needs FOUNDRY_PROJECT_ENDPOINT (https://<account>.services.ai.azure.com/api/projects/<project>) and an az login.
"""
import datetime as dt
import json
import os
import time

import requests
from azure.identity import AzureCliCredential

EP = os.environ["FOUNDRY_PROJECT_ENDPOINT"].rstrip("/")
SCOPE = "https://ai.azure.com/.default"
HDRS = ("x-agent-session-id", "x-ms-region", "apim-request-id", "x-request-id", "x-ms-request-id")


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds")


class Tok:
    def __init__(self):
        # One az call takes ~8 s on this laptop; the 10 s default timeout failed mid-run (2026-11-24).
        self.cred = AzureCliCredential(process_timeout=90)
        self.tok = None

    def get(self):
        if self.tok is None or self.tok.expires_on - time.time() < 300:
            self.tok = self.cred.get_token(SCOPE)
        return self.tok.token


def latency_headers(r):
    # Learn, Debug a hosted agent > Diagnose invocation latency: x-ms-debug-latency-* values are integer ms.
    return {k.lower(): v for k, v in r.headers.items() if k.lower().startswith("x-ms-debug-latency-")}


def stored_latency(sess, tok, agent, response_id):
    """GET a response by id: the service returns the original request's latency values as headers."""
    url = f"{EP}/agents/{agent}/endpoint/protocols/openai/responses/{response_id}?api-version=v1"
    r = sess.get(url, headers={"Authorization": f"Bearer {tok.get()}"}, timeout=60)
    return {"http_status": r.status_code, "latency": latency_headers(r)}


def call(sess, tok, agent, text, session_id=None, timeout=300, debug_latency=False):
    body = {"input": text, "stream": True}
    if session_id:
        body["agent_session_id"] = session_id
    rec = {"agent": agent, "input": text, "sent_session_id": session_id, "start_utc": now()}
    headers = {"Authorization": f"Bearer {tok.get()}", "Content-Type": "application/json",
               "Accept": "text/event-stream"}
    if debug_latency:
        headers["x-ms-debug-latency-enabled"] = "true"
    url = f"{EP}/agents/{agent}/endpoint/protocols/openai/responses?api-version=v1"
    t0 = time.perf_counter()
    try:
        r = sess.post(url, headers=headers, json=body, stream=True, timeout=timeout)
    except requests.RequestException as e:
        rec.update(error=f"{type(e).__name__}: {e}", t_total_s=round(time.perf_counter() - t0, 4))
        return rec
    rec["t_headers_s"] = round(time.perf_counter() - t0, 4)
    rec["http_status"] = r.status_code
    rec["headers"] = {h: r.headers.get(h) for h in HDRS if r.headers.get(h)}
    if debug_latency:
        rec["latency_headers"] = latency_headers(r)
    first_event = first_delta = terminal = None
    out_text, types, body_session, raw_err, tool_calls = "", [], None, None, []
    if r.status_code != 200:
        raw_err = r.text[:4000]
    else:
        for line in r.iter_lines(decode_unicode=True):
            if not line or not line.startswith("data:"):
                continue
            t = time.perf_counter() - t0
            if first_event is None:
                first_event = t
            try:
                ev = json.loads(line[5:].strip())
            except ValueError:
                continue
            typ = ev.get("type")
            types.append(typ)
            if typ == "response.output_text.delta":
                if first_delta is None:
                    first_delta = t
                out_text += ev.get("delta", "")
            if typ == "response.output_item.added":
                item = ev.get("item") or {}
                if item.get("type") not in (None, "message"):
                    tool_calls.append({"t_s": round(t, 4), "type": item.get("type"), "name": item.get("name")})
            resp = ev.get("response")
            if isinstance(resp, dict) and resp.get("id"):
                rec["response_id"] = resp["id"]
            if isinstance(resp, dict) and resp.get("agent_session_id"):
                body_session = resp["agent_session_id"]
            if isinstance(resp, dict) and resp.get("usage"):
                rec["usage"] = resp["usage"]
                rec["model"] = resp.get("model")
            if typ in ("response.completed", "response.failed", "response.incomplete", "error"):
                terminal = t
                rec["terminal_type"] = typ
                if typ != "response.completed":
                    raw_err = json.dumps(ev)[:4000]
    rec["t_total_s"] = round(time.perf_counter() - t0, 4)
    rec["t_first_event_s"] = round(first_event, 4) if first_event is not None else None
    rec["t_first_delta_s"] = round(first_delta, 4) if first_delta is not None else None
    rec["t_terminal_s"] = round(terminal, 4) if terminal is not None else None
    rec["event_types"] = types
    rec["tool_calls"] = tool_calls
    rec["body_session_id"] = body_session
    rec["output_text"] = out_text[:6000]
    if raw_err:
        rec["error_body"] = raw_err
    try:
        rec["agent_info"] = json.loads(out_text)
    except ValueError:
        pass
    return rec


def session_of(rec):
    return (rec.get("headers") or {}).get("x-agent-session-id") or rec.get("body_session_id")
