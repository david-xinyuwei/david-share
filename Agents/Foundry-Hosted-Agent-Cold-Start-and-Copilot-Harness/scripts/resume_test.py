"""Resume a session after idle suspension and check what survived (Learn step 5).

Usage: python resume_test.py <out_dir> <label> <sessions_per_agent> <wait_s> <agent> [<agent> ...]
Phase 1, per agent and session: "write:<token>" in a new session, then "read" in the same session.
Phase 2: wait <wait_s> seconds (longer than the version's idle timeout) and read each session's status.
Phase 3: "read" again in each session (the resume), then one more "read" (warm after resume).
The echo_state agent reports whether the token is still in $HOME/state.txt and in process memory.
"""
import json
import secrets
import sys
import time
from pathlib import Path

import requests

from ha_call import EP, Tok, call, now, session_of


def session_status(sess, tok, agent, sid):
    r = sess.get(f"{EP}/agents/{agent}/endpoint/sessions/{sid}?api-version=v1",
                 headers={"Authorization": f"Bearer {tok.get()}"}, timeout=60)
    try:
        body = r.json()
    except ValueError:
        body = {"raw": r.text[:500]}
    return {"http_status": r.status_code, "status": body.get("status"), "body": body}


def main():
    out = Path(sys.argv[1])
    label, k, wait_s = sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    agents = sys.argv[5:]
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{label}.jsonl"
    tok, sess = Tok(), requests.Session()
    tok.get()
    sessions = []
    with path.open("a", encoding="utf-8") as f:
        def write(rec):
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()

        for i in range(k):
            for agent in (agents if i % 2 == 0 else list(reversed(agents))):
                token = secrets.token_hex(6)
                w = call(sess, tok, agent, f"write:{token}")
                w.update(kind="write", idx=i, token=token)
                write(w)
                sid = session_of(w)
                print(f"{now()} {agent} #{i} write {w.get('http_status')} total={w.get('t_total_s')}s sid={sid}", flush=True)
                if not sid:
                    continue
                r = call(sess, tok, agent, "read", sid)
                r.update(kind="read_before_idle", idx=i, token=token)
                write(r)
                sessions.append((agent, i, sid, token))
        print(f"{now()} waiting {wait_s}s for idle suspension", flush=True)
        time.sleep(wait_s)
        for agent, i, sid, token in sessions:
            st = session_status(sess, tok, agent, sid)
            st.update(kind="status_after_idle", agent=agent, idx=i, sid=sid, at_utc=now())
            write(st)
            res = call(sess, tok, agent, "read", sid)
            res.update(kind="resume", idx=i, token=token)
            write(res)
            info = res.get("agent_info") or {}
            print(f"{now()} {agent} #{i} status={st.get('status')} resume {res.get('http_status')} "
                  f"total={res.get('t_total_s')}s file={info.get('file_token') == token} "
                  f"memory={info.get('memory_token') == token} uptime={info.get('proc_uptime_s')}", flush=True)
            warm = call(sess, tok, agent, "read", sid)
            warm.update(kind="read_after_resume", idx=i, token=token)
            write(warm)
    print(f"{now()} DONE {path}", flush=True)


if __name__ == "__main__":
    main()
