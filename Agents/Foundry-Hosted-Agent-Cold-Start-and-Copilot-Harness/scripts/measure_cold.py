"""Cold vs warm latency of hosted agents, snapshot off vs on (Learn: Check latency and restore behavior, step 1-3).

Usage: python measure_cold.py <out_dir> <label> <rounds> <warm_per_session> <prompt_file> <agent> [<agent> ...]
Each round, for each agent (order alternates per round): one request without agent_session_id
(a new session, so a new sandbox: cold start), then <warm_per_session> requests in the same session.
Every request is appended to <out_dir>/<label>.jsonl as it completes.
"""
import json
import sys
import time
from pathlib import Path

import requests

from ha_call import Tok, call, now, session_of


def main():
    out = Path(sys.argv[1])
    label, rounds, warm_n = sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    prompt = Path(sys.argv[5]).read_text(encoding="utf-8").strip()
    agents = sys.argv[6:]
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{label}.jsonl"
    tok, sess = Tok(), requests.Session()
    tok.get()  # token fetched before any timed request
    with path.open("a", encoding="utf-8") as f:
        def write(rec):
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()

        for i in range(1, rounds + 1):
            order = agents if i % 2 else list(reversed(agents))
            for agent in order:
                cold = call(sess, tok, agent, prompt)
                cold.update(kind="cold", round=i)
                write(cold)
                sid = session_of(cold)
                ok = cold.get("terminal_type") == "response.completed"
                print(f"{now()} r{i} {agent} cold {cold.get('http_status')} first_event={cold.get('t_first_event_s')}s "
                      f"total={cold.get('t_total_s')}s sid={sid}", flush=True)
                if not ok or not sid:
                    print(f"   error: {str(cold.get('error_body') or cold.get('error'))[:300]}", flush=True)
                    continue
                for w in range(1, warm_n + 1):
                    warm = call(sess, tok, agent, prompt, sid)
                    warm.update(kind=f"warm{w}", round=i)
                    write(warm)
                    print(f"{now()} r{i} {agent} warm{w} {warm.get('http_status')} "
                          f"first_event={warm.get('t_first_event_s')}s total={warm.get('t_total_s')}s", flush=True)
            time.sleep(2)
    print(f"{now()} DONE {path}", flush=True)


if __name__ == "__main__":
    main()
