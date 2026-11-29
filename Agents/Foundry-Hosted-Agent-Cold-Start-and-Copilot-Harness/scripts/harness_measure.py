"""Turn latency, tool use and workspace persistence of a Copilot harness (managed) agent.

Usage:
  python harness_measure.py coldwarm <out_dir> <n>          n new conversations, same trivial prompt twice in each
  python harness_measure.py scenario <out_dir>              one conversation: skill question, call to the hosted
                                                            agent, write a workspace file, read sandbox identity
  python harness_measure.py resume <out_dir> <state.json> [label]   same conversation after idle: read the file again
  python harness_measure.py isolate <out_dir>               a new conversation looks for the file
  python harness_measure.py persist <out_dir> <n> <wait_s>  n new conversations write a token and report the
                                                            sandbox uptime and clock; after <wait_s> the same
                                                            conversations read it back (resume), then once more (warm)
  python harness_measure.py procs <out_dir> <n> <wait_s>    n new conversations start a background process; after
                                                            <wait_s> the same conversations check it is still running
Every turn goes to the agent endpoint with a conversation, as Learn requires for harness agents, and is
appended to <out_dir>/harness_turns.jsonl with its event timeline. Each request also asks for the service's
latency headers (x-ms-debug-latency-enabled: true) and records any that come back.
"""
import json
import os
import secrets
import sys
import time
from pathlib import Path

import requests

from ha_call import EP, Tok, now

AGENT = os.environ.get("HARNESS_AGENT", "deal-desk-harness")
BASE = f"{EP}/agents/{AGENT}/endpoint/protocols/openai"
PROBE = ("Run these two shell commands and show their raw output in a code block, nothing else: "
         "cat /proc/uptime ; hostname")
CLOCK = "cat /proc/uptime ; date -u +%H:%M:%S ; ls -ld --time-style=+%H:%M:%S . data outputs"
# The harness sandbox has no `ps` (first attempt, 2026-11-28 15:12 UTC), so the check reads /proc.
BG_CHECK = ("P=$(cat bg.pid) ; test -d /proc/$P && echo ALIVE $P $(tr '\\0' ' ' < /proc/$P/cmdline) "
            "|| echo PROCESS_GONE $P ; cat /proc/uptime")
BG_START = "nohup sleep 1000000 >/dev/null 2>&1 & echo $! > bg.pid ; sleep 1 ; " + BG_CHECK


def new_conversation(sess, tok):
    t0 = time.perf_counter()
    r = sess.post(f"{BASE}/conversations?api-version=v1", json={},
                  headers={"Authorization": f"Bearer {tok.get()}"}, timeout=120)
    r.raise_for_status()
    return r.json()["id"], round(time.perf_counter() - t0, 4)


def turn(sess, tok, conv, text, label):
    rec = {"agent": AGENT, "label": label, "conversation": conv, "input": text, "start_utc": now()}
    headers = {"Authorization": f"Bearer {tok.get()}", "Content-Type": "application/json",
               "Accept": "text/event-stream", "x-ms-debug-latency-enabled": "true"}
    t0 = time.perf_counter()
    try:
        r = sess.post(f"{BASE}/responses?api-version=v1", headers=headers, timeout=900, stream=True,
                      json={"input": text, "conversation": conv, "stream": True})
    except requests.RequestException as e:
        rec.update(error=f"{type(e).__name__}: {e}", t_total_s=round(time.perf_counter() - t0, 4))
        return rec
    rec["http_status"] = r.status_code
    rec["t_headers_s"] = round(time.perf_counter() - t0, 4)
    rec["latency_headers"] = {k.lower(): v for k, v in r.headers.items() if k.lower().startswith("x-ms-debug-latency-")}
    timeline, first_type, text_out, raw_err = [], {}, "", None
    if r.status_code != 200:
        raw_err = r.text[:4000]
    else:
        for line in r.iter_lines(decode_unicode=True):
            if not line or not line.startswith("data:"):
                continue
            t = round(time.perf_counter() - t0, 4)
            try:
                ev = json.loads(line[5:].strip())
            except ValueError:
                continue
            typ = ev.get("type")
            first_type.setdefault(typ, t)
            if typ == "response.output_text.delta":
                text_out += ev.get("delta", "")
            if typ in ("response.output_item.added", "response.output_item.done"):
                item = ev.get("item") or {}
                entry = {"t_s": t, "event": typ.rsplit(".", 1)[1], "item_type": item.get("type"),
                         "name": item.get("name") or item.get("server_label")}
                if typ.endswith("done") and item.get("type") not in ("message", "reasoning"):
                    entry["item"] = json.dumps(item, ensure_ascii=False)[:1500]
                timeline.append(entry)
            resp = ev.get("response")
            if isinstance(resp, dict) and resp.get("usage"):
                rec["usage"] = resp["usage"]
            if typ in ("response.completed", "response.failed", "response.incomplete", "error"):
                rec["terminal_type"] = typ
                if typ != "response.completed":
                    raw_err = json.dumps(ev)[:4000]
    rec["t_total_s"] = round(time.perf_counter() - t0, 4)
    rec["first_event_by_type_s"] = first_type
    rec["t_first_event_s"] = min(first_type.values()) if first_type else None
    rec["t_first_text_s"] = first_type.get("response.output_text.delta")
    rec["timeline"] = timeline
    rec["output_text"] = text_out[:8000]
    if raw_err:
        rec["error_body"] = raw_err
    return rec


def main():
    mode, out = sys.argv[1], Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    tok, sess = Tok(), requests.Session()
    tok.get()
    path = out / "harness_turns.jsonl"
    f = path.open("a", encoding="utf-8")

    def go(conv, text, label, **extra):
        rec = turn(sess, tok, conv, text, label)
        rec.update(extra)
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        f.flush()
        tools = [f"{e['item_type']}:{e['name']}" for e in rec.get("timeline", []) if e["event"] == "added"
                 and e["item_type"] not in ("message", "reasoning")]
        print(f"{now()} {label} {rec.get('http_status')} {rec.get('terminal_type')} first_event={rec.get('t_first_event_s')}s "
              f"first_text={rec.get('t_first_text_s')}s total={rec.get('t_total_s')}s tools={tools}", flush=True)
        if rec.get("error_body") or rec.get("error"):
            print("   error:", str(rec.get("error_body") or rec.get("error"))[:600], flush=True)
        return rec

    if mode == "coldwarm":
        for i in range(1, int(sys.argv[3]) + 1):
            conv, secs = new_conversation(sess, tok)
            print(f"{now()} conversation #{i} created in {secs}s", flush=True)
            go(conv, "Reply with the single word READY.", f"coldwarm{i}_turn1")
            go(conv, "Reply with the single word READY.", f"coldwarm{i}_turn2")
    elif mode == "scenario":
        conv, secs = new_conversation(sess, tok)
        print(f"{now()} conversation created in {secs}s", flush=True)
        go(conv, "Under Caldova's pricing policy, what is the margin floor, and who must approve a deal at 26.4% "
                 "gross margin? Read your skill files and name the file you used.", "scenario_skill")
        go(conv, "Model Northwind's ask (DEAL-NW-001) with the Deal Economics agent: give the ask's gross margin "
                 "against the floor, the required approver and the recommended counter.", "scenario_hosted")
        go(conv, "Write those numbers to notes/northwind.md in your workspace. Then run `ls -la notes` and "
                 "`wc -c notes/northwind.md` in the shell and show the raw output.", "scenario_write")
        go(conv, PROBE, "scenario_probe")
        (out / "scenario_state.json").write_text(json.dumps({"conversation": conv, "written_utc": now()}),
                                                 encoding="utf-8")
    elif mode == "resume":
        state = json.loads(Path(sys.argv[3]).read_text(encoding="utf-8"))
        go(state["conversation"], "Show the first 5 lines of notes/northwind.md in your workspace. Then " + PROBE[0].lower()
           + PROBE[1:], sys.argv[4] if len(sys.argv) > 4 else "resume_after_idle")
    elif mode == "isolate":
        conv, _ = new_conversation(sess, tok)
        go(conv, "Is there a file notes/northwind.md in your workspace? Run `ls -la` and `ls -la notes` in the "
                 "shell and show the raw output.", "isolate_new_conversation")
    elif mode == "persist":
        n, wait_s = int(sys.argv[3]), int(sys.argv[4])
        convs = []
        for i in range(1, n + 1):
            created_utc = now()
            conv, secs = new_conversation(sess, tok)
            token = secrets.token_hex(6)
            go(conv, f"Write the single line {token} to notes/state.txt in your workspace. Then run this in the shell "
                     f"and show its raw output in a code block, nothing else: {CLOCK}", f"persist{i}_write",
               conversation_created_utc=created_utc, conversation_create_s=secs, token=token)
            convs.append((i, conv, token))
        print(f"{now()} waiting {wait_s}s", flush=True)
        time.sleep(wait_s)
        for i, conv, token in convs:
            for kind in ("resume", "warm"):
                go(conv, f"Run this in the shell and show its raw output in a code block, nothing else: "
                         f"cat notes/state.txt ; {CLOCK}", f"persist{i}_{kind}", token=token)
    elif mode == "procs":
        n, wait_s = int(sys.argv[3]), int(sys.argv[4])
        convs = []
        for i in range(1, n + 1):
            conv, _ = new_conversation(sess, tok)
            go(conv, f"Run exactly this in the shell and show its raw output in a code block, nothing else: {BG_START}",
               f"procs{i}_start")
            convs.append((i, conv))
        print(f"{now()} waiting {wait_s}s", flush=True)
        time.sleep(wait_s)
        for i, conv in convs:
            for kind in ("resume", "warm"):
                go(conv, f"Run exactly this in the shell and show its raw output in a code block, nothing else: {BG_CHECK}",
                   f"procs{i}_{kind}")
    elif mode == "procs_check":
        # Same conversations as the procs run already in harness_turns.jsonl; one more turn each.
        starts = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if '"procs' in l]
        for r in starts:
            if r["label"].endswith("_start"):
                go(r["conversation"], f"Run exactly this in the shell and show its raw output in a code block, nothing "
                                      f"else: {BG_CHECK}", r["label"].replace("_start", "_check"))
    f.close()


if __name__ == "__main__":
    main()
