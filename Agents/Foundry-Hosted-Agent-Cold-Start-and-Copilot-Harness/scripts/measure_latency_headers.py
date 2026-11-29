"""The service's own latency breakdown for cold, warm and resumed requests (Learn: Debug a hosted agent >
Diagnose invocation latency). Every request carries x-ms-debug-latency-enabled: true.

Usage:
  python measure_latency_headers.py cold <out_dir> <label> <rounds> <warm_per_session> <prompt_file> <agent>...
  python measure_latency_headers.py resume <out_dir> <label> <sessions_per_agent> <wait_s> <agent>...
  python measure_latency_headers.py stored <out_dir> <label>      GET each recorded response id afterwards
Rows go to <out_dir>/<label>.jsonl; stored values to <out_dir>/<label>_stored.jsonl.
"""
import json
import sys
import time
from pathlib import Path

import requests

from ha_call import Tok, call, now, session_of, stored_latency

SHORT = {"x-ms-debug-latency-session-start-type": "start", "x-ms-debug-latency-platform-preprocessing-ms": "pre",
         "x-ms-debug-latency-infra-setup-ms": "infra", "x-ms-debug-latency-container-readiness-ms": "ready",
         "x-ms-debug-latency-container-response-ms": "resp", "x-ms-debug-latency-response-begin-ms": "begin"}


def brief(rec):
    lat = rec.get("latency_headers") or {}
    return " ".join(f"{SHORT.get(k, k.replace('x-ms-debug-latency-', ''))}={v}" for k, v in lat.items())


def main():
    mode, out, label = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
    out.mkdir(parents=True, exist_ok=True)
    tok, sess = Tok(), requests.Session()
    tok.get()
    path = out / f"{label}.jsonl"
    if mode == "stored":
        rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
        with (out / f"{label}_stored.jsonl").open("a", encoding="utf-8") as f:
            for r in rows:
                if not r.get("response_id"):
                    continue
                s = stored_latency(sess, tok, r["agent"], r["response_id"])
                s.update(agent=r["agent"], kind=r.get("kind"), round=r.get("round"), idx=r.get("idx"),
                         response_id=r["response_id"], at_utc=now())
                f.write(json.dumps(s, ensure_ascii=False) + "\n")
                print(f"{now()} {r['agent']} {r.get('kind')} GET {s['http_status']} {s['latency']}", flush=True)
        return
    f = path.open("a", encoding="utf-8")

    def write(rec):
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        f.flush()

    if mode == "cold":
        rounds, warm_n = int(sys.argv[4]), int(sys.argv[5])
        prompt = Path(sys.argv[6]).read_text(encoding="utf-8").strip()
        agents = sys.argv[7:]
        for i in range(1, rounds + 1):
            for agent in (agents if i % 2 else list(reversed(agents))):
                cold = call(sess, tok, agent, prompt, debug_latency=True)
                cold.update(kind="cold", round=i)
                write(cold)
                sid = session_of(cold)
                print(f"{now()} r{i} {agent} cold {cold.get('http_status')} first_event={cold.get('t_first_event_s')}s "
                      f"total={cold.get('t_total_s')}s | {brief(cold)}", flush=True)
                if cold.get("terminal_type") != "response.completed" or not sid:
                    print(f"   error: {str(cold.get('error_body') or cold.get('error'))[:300]}", flush=True)
                    continue
                for w in range(1, warm_n + 1):
                    warm = call(sess, tok, agent, prompt, sid, debug_latency=True)
                    warm.update(kind=f"warm{w}", round=i)
                    write(warm)
                    print(f"{now()} r{i} {agent} warm{w} {warm.get('http_status')} "
                          f"first_event={warm.get('t_first_event_s')}s | {brief(warm)}", flush=True)
            time.sleep(2)
    elif mode == "resume":
        k, wait_s, agents = int(sys.argv[4]), int(sys.argv[5]), sys.argv[6:]
        sessions = []
        for i in range(k):
            for agent in (agents if i % 2 == 0 else list(reversed(agents))):
                w = call(sess, tok, agent, f"write:lat{i}", debug_latency=True)
                w.update(kind="write", idx=i)
                write(w)
                sid = session_of(w)
                print(f"{now()} {agent} #{i} write {w.get('http_status')} | {brief(w)}", flush=True)
                if sid:
                    sessions.append((agent, i, sid))
        print(f"{now()} waiting {wait_s}s for idle suspension", flush=True)
        time.sleep(wait_s)
        for agent, i, sid in sessions:
            res = call(sess, tok, agent, "read", sid, debug_latency=True)
            res.update(kind="resume", idx=i)
            write(res)
            print(f"{now()} {agent} #{i} resume {res.get('http_status')} first_event={res.get('t_first_event_s')}s "
                  f"| {brief(res)}", flush=True)
            again = call(sess, tok, agent, "read", sid, debug_latency=True)
            again.update(kind="read_after_resume", idx=i)
            write(again)
    f.close()
    print(f"{now()} DONE {path}", flush=True)


if __name__ == "__main__":
    main()
