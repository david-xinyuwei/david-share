"""Turn the rows of one run into summary.json, the only source of the numbers in README and docs/RESULTS.

Usage: python scripts/analyze.py <rows_dir> <summary.json>

<rows_dir> holds the files the run scripts write (see docs/TESTING.md): environment.json, deploy.json,
canary_echo.jsonl, cold_echo.jsonl, cold_deal.jsonl, resume_echo.jsonl, lat_echo.jsonl, lat_deal.jsonl,
lat_resume.jsonl and harness_turns.jsonl. A missing file fails the run; nothing falls back to published data.

Cold start of one session = first-event time of its first request minus the mean first-event time of the
warm requests in the same session. The first server-sent event is sent before the agent calls a model, so
this excludes model time, and the client's network time cancels out. The same difference on total time is
reported alongside.

Requests sent on a newly opened client connection (see mark_new_connection) are kept out of every latency
statistic and listed under new_connection, with the client and service times that show the difference.
"""
import json
import re
import statistics as st
import sys
from pathlib import Path

REQUIRED = ["environment.json", "deploy.json", "canary_echo.jsonl", "cold_echo.jsonl", "cold_deal.jsonl",
            "resume_echo.jsonl", "lat_echo.jsonl", "lat_deal.jsonl", "lat_resume.jsonl", "harness_turns.jsonl"]
# What Microsoft published, for comparison only (not measured here).
OFFICIAL = {"brk240_p90_s": 1.3,
            "brk240_source": "Ignite 2026 BRK240 recording, 23:42-23:50: 'Based on our benchmark, our cold start time "
                              "with memory snapshots for P90 is 1.3 seconds.'"}
LAT_FIELDS = {"platform_preprocessing_ms": "x-ms-debug-latency-platform-preprocessing-ms",
              "infra_setup_ms": "x-ms-debug-latency-infra-setup-ms",
              "container_readiness_ms": "x-ms-debug-latency-container-readiness-ms",
              "container_response_ms": "x-ms-debug-latency-container-response-ms",
              "response_begin_ms": "x-ms-debug-latency-response-begin-ms"}
# A request sent on a newly opened HTTPS connection: the first request of a client run, or the first after the run
# sent nothing for more than PAUSE_S seconds. connection_probe.py found the connection still open after a pause of
# 120 s and re-opened after 180 s; in the measurement runs every pause inside a run lasted under 4 s or at least 300 s,
# so any limit in between gives the same split. A harness turn that opens a new conversation is not counted: the
# untimed call that created the conversation was sent just before it.
PAUSE_S = 120
NEW_CONVERSATION_TURN = re.compile(r"^(coldwarm\d+_turn1|persist\d+_write|procs\d+_start|scenario_skill|isolate_new_conversation)$")


def harness_run(r):
    """Each harness_measure.py command is one client run; its rows share a label prefix."""
    label = r["label"]
    m = re.match(r"^(coldwarm|scenario|persist)", label)
    if m:
        return m.group(1)
    if re.match(r"^procs\d+_check$", label):
        return "procs_check"
    return "procs" if label.startswith("procs") else label


def mark_new_connection(rows, run_of=lambda r: "run"):
    """Set pause_before_s and new_connection on every timed request. A session status read (resume_test.py) is a
    request sent on the connection but is not timed itself."""
    import datetime as dt
    ts = dt.datetime.fromisoformat
    runs = {}
    for r in rows:
        if r.get("start_utc") or r.get("at_utc"):
            runs.setdefault(run_of(r), []).append(r)
    for rs in runs.values():
        prev_end = None
        for r in sorted(rs, key=lambda r: r.get("start_utc") or r["at_utc"]):
            start = ts(r.get("start_utc") or r["at_utc"])
            pause = None if prev_end is None else round((start - prev_end).total_seconds(), 1)
            if r.get("t_total_s") is not None:
                r["pause_before_s"] = pause
                r["new_connection"] = (not NEW_CONVERSATION_TURN.match(r.get("label") or "")
                                       and (pause is None or pause > PAUSE_S))
            prev_end = start + dt.timedelta(seconds=r.get("t_total_s") or 0)
    return rows


def connection_evidence(files):
    """Every request on a new connection, and the client time to response headers minus the service's own
    response-begin time for requests that carried the latency headers: new connections against all others."""
    groups = {k: {"client_minus_service_s": [], "platform_preprocessing_ms": []} for k in ("new_connection", "other")}
    listed = []
    for name, rows in files.items():
        for r in sorted(rows, key=lambda r: r.get("start_utc") or ""):
            if "new_connection" not in r:
                continue
            lat = r.get("latency_headers") or {}
            begin, pre = lat.get(LAT_FIELDS["response_begin_ms"]), lat.get(LAT_FIELDS["platform_preprocessing_ms"])
            gap = None
            if begin is not None and r.get("t_headers_s") is not None and r.get("http_status") == 200:
                gap = round(r["t_headers_s"] - int(begin) / 1000, 4)
                g = groups["new_connection" if r["new_connection"] else "other"]
                g["client_minus_service_s"].append(gap)
                if pre is not None:
                    g["platform_preprocessing_ms"].append(int(pre))
            if r["new_connection"]:
                listed.append({"file": name, "request": r.get("label") or r.get("kind"), "agent": r["agent"],
                               "round": r.get("round"), "start_utc": r["start_utc"], "pause_before_s": r["pause_before_s"],
                               "first_event_s": r.get("t_first_event_s"), "client_minus_service_s": gap,
                               "platform_preprocessing_ms": int(pre) if pre is not None else None,
                               "response_begin_ms": int(begin) if begin is not None else None})
    return {"pause_s": PAUSE_S, "requests_marked": len(listed),
            "first_of_run": sum(1 for x in listed if x["pause_before_s"] is None), "after_pause": sum(
                1 for x in listed if x["pause_before_s"] is not None), "requests": listed,
            **{k: {m: stats(v) for m, v in g.items()} for k, g in groups.items()}}


def probe_summary(rows):
    """connection_probe.py: cost of a new connection from the client, and which pauses closed the reused one."""
    hs = [r for r in rows if r["kind"] == "handshake"]
    pairs = [r for r in rows if r["kind"] == "pair"]
    pauses = sorted((r for r in rows if r["kind"] == "pause"), key=lambda r: r["pause_s"])
    gets = [g for r in pairs for g in (r["first"], r["second"])] + [g for r in pauses for g in (r["before"], r["after"])]
    kept = [r["idle_s"] for r in pauses if not r["after"]["new_socket"]]
    reopened = [r["idle_s"] for r in pauses if r["after"]["new_socket"]]
    return {"handshakes": len(hs), **{k: stats([r[k] for r in hs]) for k in ("dns_ms", "tcp_ms", "tls_ms")},
            "tcp_plus_tls_ms": stats([r["tcp_ms"] + r["tls_ms"] for r in hs]),
            "tls_versions": sorted({r["tls_version"] for r in hs}),
            "gets": len(gets), "get_statuses": sorted({g["status"] for g in gets}),
            "get_on_new_socket_s": stats([r["first"]["t_s"] for r in pairs if r["first"]["new_socket"]]),
            "get_on_same_socket_s": stats([r["second"]["t_s"] for r in pairs if not r["second"]["new_socket"]]),
            "after_pause": [{"pause_s": r["pause_s"], "idle_s": r["idle_s"], "new_socket": r["after"]["new_socket"],
                             "get_s": r["after"]["t_s"]} for r in pauses],
            "longest_idle_connection_kept_s": max(kept) if kept else None,
            "shortest_idle_connection_reopened_s": min(reopened) if reopened else None}


def pct(xs, p):
    xs = sorted(xs)
    if not xs:
        return None
    k = (len(xs) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(xs) - 1)
    return round(xs[lo] + (xs[hi] - xs[lo]) * (k - lo), 4)


def stats(xs):
    """Four decimals, so that a page showing two decimals rounds once (4.5456 -> 4.55, not 4.546 -> 4.545 -> 4.54)."""
    xs = [x for x in xs if x is not None]
    if not xs:
        return {"n": 0}
    return {"n": len(xs), "min": round(min(xs), 4), "p50": round(st.median(xs), 4), "p90": pct(xs, 0.9),
            "max": round(max(xs), 4), "mean": round(st.mean(xs), 4)}


def load(path):
    rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    if not rows:
        raise SystemExit(f"{path.name}: no rows")
    return rows


def cold_summary(rows):
    out = {}
    for agent in sorted({r["agent"] for r in rows}):
        by_round = {}
        for r in rows:
            if r["agent"] == agent:
                by_round.setdefault(r["round"], []).append(r)
        cold_fe, cold_tot, warm_fe, warm_tot, pure_fe, pure_tot = [], [], [], [], [], []
        nonces, homes, restores, fails, newconn = set(), set(), [], [], []
        for rnd, rs in sorted(by_round.items()):
            colds = [x for x in rs if x["kind"] == "cold"]
            if len(colds) != 1:
                raise SystemExit(f"{agent} round {rnd}: {len(colds)} cold rows")
            cold = colds[0]
            warms = [x for x in rs if x["kind"].startswith("warm") and x.get("terminal_type") == "response.completed"]
            if cold.get("terminal_type") != "response.completed":
                fails.append({"round": rnd, "status": cold.get("http_status")})
                continue
            info = cold.get("agent_info") or {}
            if info:
                nonces.add(info.get("startup_nonce"))
                homes.add(info.get("home"))
                restores.append(info.get("restores"))
            if cold.get("new_connection"):
                wfe = st.mean(w["t_first_event_s"] for w in warms) if warms else None
                newconn.append({"round": rnd, "first_event_s": cold["t_first_event_s"],
                                "cold_start_first_event_s": round(cold["t_first_event_s"] - wfe, 3) if warms else None})
                continue
            cold_fe.append(cold["t_first_event_s"])
            cold_tot.append(cold["t_total_s"])
            if warms:
                wfe = st.mean(w["t_first_event_s"] for w in warms)
                wtot = st.mean(w["t_total_s"] for w in warms)
                warm_fe += [w["t_first_event_s"] for w in warms]
                warm_tot += [w["t_total_s"] for w in warms]
                pure_fe.append(cold["t_first_event_s"] - wfe)
                pure_tot.append(cold["t_total_s"] - wtot)
        out[agent] = {"sessions": len(by_round), "failed_first_requests": fails,
                      "sessions_measured": len(pure_fe), "new_connection_first_requests": newconn,
                      "cold_first_event_s": stats(cold_fe), "warm_first_event_s": stats(warm_fe),
                      "cold_start_first_event_s": stats(pure_fe), "cold_total_s": stats(cold_tot),
                      "warm_total_s": stats(warm_tot), "cold_start_total_s": stats(pure_tot),
                      "per_session_cold_start_first_event_s": [round(x, 3) for x in pure_fe],
                      "sessions_cold_start_over_2s": sum(1 for x in pure_fe if x > 2),
                      "sessions_cold_start_over_5s": sum(1 for x in pure_fe if x > 5),
                      "distinct_startup_nonces": len(nonces) if nonces else None,
                      "home_dirs": sorted(h for h in homes if h), "after_restore_runs": sorted(set(restores))}
    return out


def snapshot_timing(rows, deploy):
    """When each probe agent's process started, against its deployment window and its first request."""
    import datetime as dt
    iso = lambda ts: dt.datetime.fromtimestamp(ts, dt.timezone.utc).isoformat(timespec="seconds") if ts else None
    parse = lambda s: dt.datetime.fromisoformat(s)
    out = {}
    for agent in sorted({r["agent"] for r in rows}):
        rs = sorted((r for r in rows if r["agent"] == agent), key=lambda r: r["start_utc"])
        walls = sorted({(r.get("agent_info") or {}).get("startup_wall") for r in rs} - {None})
        first = rs[0]
        d = {"deploy": deploy.get(agent, {}), "first_request_utc": first["start_utc"],
             "first_request_status": first.get("http_status"), "requests": len(rs),
             "distinct_process_start_times": len(walls),
             "earliest_process_start_utc": iso(walls[0]) if walls else None}
        dep = deploy.get(agent, {})
        if walls and dep.get("create_call_utc") and dep.get("active_seen_utc"):
            start = dt.datetime.fromtimestamp(walls[0], dt.timezone.utc)
            d["process_started_during_deployment"] = parse(dep["create_call_utc"]) <= start <= parse(dep["active_seen_utc"])
            d["process_start_before_first_request_s"] = round((parse(first["start_utc"]) - start).total_seconds(), 1)
        first_warm = [x for x in rs if x.get("round") == first.get("round") and x["kind"].startswith("warm")
                      and x["start_utc"] > first["start_utc"] and x.get("terminal_type") == "response.completed"]
        if first.get("terminal_type") == "response.completed" and first_warm:
            d["first_session_after_deploy_cold_start_s"] = round(
                first["t_first_event_s"] - st.mean(x["t_first_event_s"] for x in first_warm[:2]), 3)
            d["first_session_after_deploy_new_connection"] = bool(first.get("new_connection"))
        out[agent] = d
    return out


def restore_hook_failure(rows):
    r = next((x for x in rows if x["agent"] == "ha-echo-badhook"), None)
    if not r:
        return {}
    body = r.get("error_body") or ""
    try:
        err = json.loads(body).get("error", {})
    except ValueError:
        err = {}
    msg = re.sub(r"\[Request ID: [^\]]+\]", "[Request ID: <removed>]", err.get("message", ""))
    return {"http_status": r.get("http_status"), "code": err.get("code"), "type": err.get("type"), "message": msg,
            "t_total_s": r.get("t_total_s")}


def resume_summary(rows):
    out = {}
    for agent in sorted({r.get("agent") for r in rows if r.get("agent")}):
        res = [r for r in rows if r.get("agent") == agent and r.get("kind") == "resume"]
        before = {r["idx"]: r for r in rows if r.get("agent") == agent and r.get("kind") == "read_before_idle"}
        status = [r.get("status") for r in rows if r.get("agent") == agent and r.get("kind") == "status_after_idle"]
        after = [r for r in rows if r.get("agent") == agent and r.get("kind") == "read_after_resume"]
        file_kept = mem_kept = same_proc = same_nonce = 0
        for r in res:
            info = r.get("agent_info") or {}
            b = (before.get(r["idx"]) or {}).get("agent_info") or {}
            file_kept += info.get("file_token") == r["token"]
            mem_kept += info.get("memory_token") == r["token"]
            same_nonce += bool(b) and info.get("startup_nonce") == b.get("startup_nonce")
            same_proc += bool(b) and info.get("startup_wall") == b.get("startup_wall") and info.get("pid") == b.get("pid") \
                and (info.get("proc_uptime_s") or 0) > (b.get("proc_uptime_s") or 0)
        idle = []
        for r in res:
            b = before.get(r["idx"])
            if b:
                import datetime as dt
                ended = dt.datetime.fromisoformat(b["start_utc"]) + dt.timedelta(seconds=b.get("t_total_s") or 0)
                idle.append((dt.datetime.fromisoformat(r["start_utc"]) - ended).total_seconds())
        timed = [r for r in res if not r.get("new_connection")]
        out[agent] = {"sessions": len(res), "session_status_after_wait": status,
                      "idle_wall_s": stats(idle),
                      "resume_first_event_s": stats([r.get("t_first_event_s") for r in timed]),
                      "resume_total_s": stats([r.get("t_total_s") for r in timed]),
                      "resume_new_connection": [{"idx": r["idx"], "first_event_s": r.get("t_first_event_s")}
                                                for r in res if r.get("new_connection")],
                      "next_request_total_s": stats([r.get("t_total_s") for r in after]),
                      "home_file_kept": file_kept, "process_memory_kept": mem_kept,
                      "same_process_as_before": same_proc, "same_startup_value_as_before": same_nonce,
                      "proc_uptime_at_resume_s": stats([(r.get("agent_info") or {}).get("proc_uptime_s") for r in res])}
    return out


def latency_summary(rows):
    """Service-side split from the x-ms-debug-latency-* headers, per agent and session start type."""
    out = {}
    for r in rows:
        lat = r.get("latency_headers") or {}
        start = lat.get("x-ms-debug-latency-session-start-type")
        if not start or r.get("http_status") != 200 or r.get("new_connection"):
            continue
        d = out.setdefault(r["agent"], {}).setdefault(start, {"requests": 0, "kinds": set(), "client_first_event_s": [],
                                                               **{k: [] for k in LAT_FIELDS}})
        d["requests"] += 1
        d["kinds"].add(r.get("kind"))
        for k, h in LAT_FIELDS.items():
            if lat.get(h) is not None:
                d[k].append(int(lat[h]))
        d["client_first_event_s"].append(r.get("t_first_event_s"))
    for agent in out:
        for d in out[agent].values():
            d["kinds"] = sorted(k for k in d["kinds"] if k)
            for k in list(LAT_FIELDS) + ["client_first_event_s"]:
                d[k] = stats(d[k])
    return out


UPTIME = re.compile(r"^\s*(\d+(?:\.\d+)?)\s+\d+(?:\.\d+)?\s*$", re.M)


def harness_summary(rows):
    t1 = [r for r in rows if r["label"].endswith("_turn1")]
    t2 = [r for r in rows if r["label"].endswith("_turn2")]
    tok = lambda r: (r.get("usage") or {}).get("input_tokens")
    out = {"coldwarm": {"conversations": len(t1),
                        "turn1_first_event_s": stats([r["t_first_event_s"] for r in t1]),
                        "turn2_first_event_s": stats([r["t_first_event_s"] for r in t2]),
                        "turn1_total_s": stats([r["t_total_s"] for r in t1]),
                        "turn2_total_s": stats([r["t_total_s"] for r in t2]),
                        "turn1_input_tokens": stats([tok(r) for r in t1]),
                        "turn2_input_tokens": stats([tok(r) for r in t2]),
                        "turn2_cached_input_tokens": stats([((r.get("usage") or {}).get("input_tokens_details") or {})
                                                            .get("cached_tokens") for r in t2])}}
    for r in rows:
        if not r["label"].startswith(("scenario", "resume", "isolate")):
            continue
        tools = [f"{e['item_type']}:{e['name']}" for e in r.get("timeline", [])
                 if e["event"] == "added" and e["item_type"] not in ("message", "reasoning")
                 and not e["item_type"].endswith("_output")]
        text = r.get("output_text") or ""
        up = UPTIME.search(text)
        d = {"status": r.get("http_status"), "terminal": r.get("terminal_type"), "start_utc": r.get("start_utc"),
             "first_event_s": r.get("t_first_event_s"), "total_s": r.get("t_total_s"),
             "new_connection": r.get("new_connection"),
             "tool_calls": tools, "tool_call_count": len(tools), "usage": r.get("usage"),
             "sandbox_uptime_s": float(up.group(1)) if up else None, "text": text[:1500]}
        out[r["label"]] = d
    import datetime as dt
    ts = lambda s: dt.datetime.fromisoformat(s)
    probe = out.get("scenario_probe", {})
    for label, d in out.items():
        if label.startswith("resume") and d.get("sandbox_uptime_s") is not None and probe.get("sandbox_uptime_s") is not None:
            gap = (ts(d["start_utc"]) - ts(probe["start_utc"])).total_seconds()
            d["wall_seconds_since_scenario_probe"] = round(gap, 1)
            d["sandbox_uptime_gain_s"] = round(d["sandbox_uptime_s"] - probe["sandbox_uptime_s"], 2)
            d["uptime_reset"] = d["sandbox_uptime_s"] < probe["sandbox_uptime_s"]
            d["note_file_shown"] = "Northwind" in d["text"] or "northwind" in d["text"]
    out["persist"] = persist_summary([r for r in rows if r["label"].startswith("persist")])
    out["procs"] = procs_summary([r for r in rows if r["label"].startswith("procs")])
    out["latency_headers"] = harness_latency([r for r in rows if r.get("latency_headers") and not r.get("new_connection")])
    # Every turn sent to a conversation that had been idle for longer than its sandbox stays up (several minutes).
    resumed = [r for r in rows if (r["label"].startswith("resume") or r["label"].endswith(("_resume", "_check")))
               and r.get("terminal_type") == "response.completed"]
    same_conn = [r for r in resumed if not r.get("new_connection")]
    new_conn = [r for r in resumed if r.get("new_connection")]
    warm = [r for r in rows if r["label"].endswith("_warm") and r.get("terminal_type") == "response.completed"]
    new = [r for r in rows if NEW_CONVERSATION_TURN.match(r["label"])]
    out["pooled"] = {"first_turn_of_new_conversation_first_event_s": stats([r.get("t_first_event_s") for r in new]),
                     "resume_after_idle_first_event_s": stats([r.get("t_first_event_s") for r in same_conn]),
                     "resume_after_idle_new_connection_first_event_s": stats([r.get("t_first_event_s") for r in new_conn]),
                     "turn_after_resume_first_event_s": stats([r.get("t_first_event_s") for r in warm]),
                     "resume_labels": [r["label"] for r in same_conn],
                     "resume_new_connection_labels": [r["label"] for r in new_conn]}
    out["idle_periods"] = idle_periods(rows)
    gains = [p["uptime_gain_s"] for p in out["idle_periods"]]
    walls = [p["idle_wall_s"] for p in out["idle_periods"]]
    out["idle_periods_summary"] = {"periods": len(gains), "uptime_reset": sum(p["uptime_reset"] for p in out["idle_periods"]),
                                   "idle_wall_s": stats(walls), "uptime_gain_s": stats(gains),
                                   "files_kept": sum(1 for p in out["idle_periods"] if p["file_kept"]),
                                   "files_checked": sum(1 for p in out["idle_periods"] if p["file_kept"] is not None),
                                   "processes_alive": sum(1 for p in out["idle_periods"] if p["process"] == "alive"),
                                   "processes_checked": sum(1 for p in out["idle_periods"] if p["process"] in ("alive", "gone"))}
    return out


def conversation_key(label):
    m = re.match(r"^(coldwarm\d+|persist\d+|procs\d+)_", label)
    if m:
        return m.group(1)
    return "scenario" if label.startswith(("scenario", "resume")) else label


def idle_periods(rows):
    """For each turn sent after a conversation sat idle: idle wall time since the previous turn ended, and how far the
    sandbox's /proc/uptime moved in between."""
    import datetime as dt
    ts = lambda s: dt.datetime.fromisoformat(s)
    convs = {}
    for r in rows:
        convs.setdefault(conversation_key(r["label"]), []).append(r)
    out = []
    for key, rs in convs.items():
        rs = sorted(rs, key=lambda r: r["start_utc"])
        prev = None
        for r in rs:
            text = r.get("output_text") or ""
            up = UPTIME.search(text)
            if not up:
                continue
            uptime = float(up.group(1))
            resumed = r["label"].startswith("resume") or r["label"].endswith(("_resume", "_check"))
            if prev and resumed:
                ended = ts(prev[0]["start_utc"]) + dt.timedelta(seconds=prev[0].get("t_total_s") or 0)
                lat = r.get("latency_headers") or {}
                token = r.get("token")
                out.append({"conversation": key, "label": r["label"], "after": prev[0]["label"],
                            "idle_wall_s": round((ts(r["start_utc"]) - ended).total_seconds(), 1),
                            "uptime_before_s": prev[1], "uptime_after_s": uptime,
                            "uptime_gain_s": round(uptime - prev[1], 2), "uptime_reset": uptime < prev[1],
                            "first_event_s": r.get("t_first_event_s"), "new_connection": r.get("new_connection"),
                            "session_start_type": lat.get("x-ms-debug-latency-session-start-type"),
                            "file_kept": (token in text) if token else (("Northwind" in text) if key == "scenario" else None),
                            "process": ("alive" if "ALIVE" in text else "gone" if "PROCESS_GONE" in text
                                        and "command not found" not in text else None)})
            prev = (r, uptime)
    return sorted(out, key=lambda p: p["label"])


def procs_summary(rows):
    """procs mode: a background process started in a new conversation, checked again after the conversation was idle."""
    convs = {}
    for r in rows:
        i, kind = r["label"][len("procs"):].split("_", 1)
        convs.setdefault(int(i), {})[kind] = r
    out = []
    for i in sorted(convs):
        d = {"conversation": i}
        for kind, r in sorted(convs[i].items(), key=lambda kv: kv[1].get("start_utc") or ""):
            text = r.get("output_text") or ""
            lat = r.get("latency_headers") or {}
            up = UPTIME.search(text)
            # The first attempt used `ps`, which the sandbox does not have; its PROCESS_GONE line is not a result.
            process = ("check_failed" if "command not found" in text else "alive" if "ALIVE" in text
                       else "gone" if "PROCESS_GONE" in text else None)
            d[kind] = {"start_utc": r.get("start_utc"), "first_event_s": r.get("t_first_event_s"),
                       "session_start_type": lat.get("x-ms-debug-latency-session-start-type"),
                       "uptime_s": float(up.group(1)) if up else None, "process": process}
        out.append(d)
    return out


CLOCK_LINE = re.compile(r"^\s*(\d\d:\d\d:\d\d)\s*$", re.M)
DIR_TIME = re.compile(r"^d\S+\s+\d+\s+\S+\s+\S+\s+\d+\s+(\d\d:\d\d:\d\d)\s+(\S+)\s*$", re.M)


def clock_probe(text):
    """Parse the output of: cat /proc/uptime ; date -u +%H:%M:%S ; ls -ld --time-style=+%H:%M:%S . data outputs"""
    up, clock = UPTIME.search(text), CLOCK_LINE.search(text)
    dirs = {name: t for t, name in DIR_TIME.findall(text)}
    return {"uptime_s": float(up.group(1)) if up else None, "sandbox_clock_utc": clock.group(1) if clock else None,
            "workspace_dir_time": dirs.get("."), "data_dir_time": dirs.get("data"), "outputs_dir_time": dirs.get("outputs")}


def persist_summary(rows):
    """persist mode: per conversation, the write turn, the resume after idle and the warm turn after it."""
    import datetime as dt
    convs = {}
    for r in rows:
        i, kind = r["label"][len("persist"):].split("_", 1)
        convs.setdefault(int(i), {})[kind] = r
    out = []
    for i in sorted(convs):
        c = convs[i]
        d = {"conversation": i}
        for kind in ("write", "resume", "warm"):
            r = c.get(kind)
            if not r:
                continue
            lat = r.get("latency_headers") or {}
            d[kind] = {"start_utc": r.get("start_utc"), "status": r.get("http_status"), "terminal": r.get("terminal_type"),
                       "first_event_s": r.get("t_first_event_s"), "total_s": r.get("t_total_s"),
                       "session_start_type": lat.get("x-ms-debug-latency-session-start-type"),
                       "infra_setup_ms": int(lat["x-ms-debug-latency-infra-setup-ms"]) if "x-ms-debug-latency-infra-setup-ms" in lat else None,
                       "container_readiness_ms": int(lat["x-ms-debug-latency-container-readiness-ms"]) if "x-ms-debug-latency-container-readiness-ms" in lat else None,
                       "response_begin_ms": int(lat["x-ms-debug-latency-response-begin-ms"]) if "x-ms-debug-latency-response-begin-ms" in lat else None,
                       "token_shown": bool(r.get("token")) and r["token"] in (r.get("output_text") or ""),
                       **clock_probe(r.get("output_text") or "")}
        w, s = d.get("write"), d.get("resume")
        if w and c["write"].get("conversation_created_utc") and w["sandbox_clock_utc"]:
            created = dt.datetime.fromisoformat(c["write"]["conversation_created_utc"])
            hh, mm, ss = map(int, w["sandbox_clock_utc"].split(":"))
            shell_at = created.replace(hour=hh, minute=mm, second=ss, microsecond=0)
            d["seconds_from_conversation_create_to_first_shell"] = round((shell_at - created).total_seconds(), 1)
            if w["uptime_s"] is not None:
                d["sandbox_booted_before_conversation_s"] = round(w["uptime_s"] - d["seconds_from_conversation_create_to_first_shell"], 1)
        if w and s and w["uptime_s"] is not None and s["uptime_s"] is not None:
            d["idle_wall_s"] = round((dt.datetime.fromisoformat(s["start_utc"]) - dt.datetime.fromisoformat(w["start_utc"])).total_seconds(), 1)
            d["uptime_gain_over_idle_s"] = round(s["uptime_s"] - w["uptime_s"], 2)
            d["uptime_reset"] = s["uptime_s"] < w["uptime_s"]
        out.append(d)
    return out


def harness_latency(rows):
    """Service-side split for harness turns, by the session start type the service reports."""
    out = {}
    for r in rows:
        lat = r["latency_headers"]
        start = lat.get("x-ms-debug-latency-session-start-type")
        if not start or r.get("http_status") != 200:
            continue
        d = out.setdefault(start, {"turns": 0, "labels": [], **{k: [] for k in LAT_FIELDS}, "client_first_event_s": []})
        d["turns"] += 1
        d["labels"].append(r["label"])
        for k, h in LAT_FIELDS.items():
            if lat.get(h) is not None:
                d[k].append(int(lat[h]))
        d["client_first_event_s"].append(r.get("t_first_event_s"))
    for d in out.values():
        for k in list(LAT_FIELDS) + ["client_first_event_s"]:
            d[k] = stats(d[k])
    return out


def main():
    rows_dir, out = Path(sys.argv[1]), Path(sys.argv[2])
    missing = [f for f in REQUIRED if not (rows_dir / f).exists()]
    if missing:
        raise SystemExit(f"missing in {rows_dir}: {missing}")
    env = json.loads((rows_dir / "environment.json").read_text(encoding="utf-8"))
    deploy = json.loads((rows_dir / "deploy.json").read_text(encoding="utf-8"))
    timed = {name: mark_new_connection(load(rows_dir / name), harness_run if name == "harness_turns.jsonl" else
                                       (lambda r: "run"))
             for name in REQUIRED if name.endswith(".jsonl")}
    canary = timed["canary_echo.jsonl"]
    cold_echo = timed["cold_echo.jsonl"]
    summary = {
        "run": env["run"],
        "official": OFFICIAL,
        "deploy": {a: {"snapshot": d["snapshot"], "cpu": d["cpu"], "memory": d["memory"],
                       "idle_timeout_s": d["idle_timeout_s"], "create_to_active_s": d["ready_s"],
                       "final_status": d["final_status"]}
                   for a, d in deploy.items()},
        "cold_echo": cold_summary(cold_echo),
        "cold_deal": cold_summary(timed["cold_deal.jsonl"]),
        "snapshot_timing_echo": snapshot_timing(canary + cold_echo, deploy),
        "restore_hook_failure": restore_hook_failure(canary),
        "resume_echo": resume_summary(timed["resume_echo.jsonl"]),
        "latency_headers": {
            "echo": latency_summary(timed["lat_echo.jsonl"]),
            "deal": latency_summary(timed["lat_deal.jsonl"]),
            "resume": latency_summary(timed["lat_resume.jsonl"]),
        },
        "harness": harness_summary(timed["harness_turns.jsonl"]),
        "new_connection": connection_evidence(timed),
    }
    if (rows_dir / "connection_probe.jsonl").exists():
        summary["new_connection"]["probe"] = probe_summary(load(rows_dir / "connection_probe.jsonl"))
    if (rows_dir / "harness_agent.json").exists():
        summary["harness_agent"] = json.loads((rows_dir / "harness_agent.json").read_text(encoding="utf-8"))
    portal = rows_dir.parent / "portal_runs.json"
    if portal.exists():
        summary["portal_runs"] = json.loads(portal.read_text(encoding="utf-8"))
    counts = {"hosted_responses_requests": 0, "session_status_reads": 0, "stored_latency_reads": 0, "harness_turns": 0}
    stored_match = stored_total = 0
    for f in sorted(rows_dir.glob("*.jsonl")):
        rows = load(f)
        if f.name == "connection_probe.jsonl":
            continue  # agent-list GETs and raw sockets; counted in new_connection.probe, not here
        if f.name == "harness_turns.jsonl":
            counts["harness_turns"] += len(rows)
        elif f.name.endswith("_stored.jsonl"):
            counts["stored_latency_reads"] += len(rows)
            # The stored values must equal the headers of the original request (Learn: Retrieve stored latency results).
            orig = {(r["agent"], r.get("kind"), r.get("round"), r.get("idx")): r.get("latency_headers") or {}
                    for r in load(rows_dir / f.name.replace("_stored", ""))}
            for s in rows:
                o = orig.get((s["agent"], s.get("kind"), s.get("round"), s.get("idx")), {})
                shared = [k for k in o if k in s["latency"]]
                if shared:
                    stored_total += 1
                    stored_match += all(o[k] == s["latency"][k] for k in shared)
        else:
            counts["session_status_reads"] += sum(1 for r in rows if r.get("kind") == "status_after_idle")
            counts["hosted_responses_requests"] += sum(1 for r in rows if r.get("kind") != "status_after_idle")
    counts["stored_latency_equal_to_original"] = stored_match
    counts["stored_latency_compared"] = stored_total
    counts["all_requests"] = (counts["hosted_responses_requests"] + counts["session_status_reads"]
                              + counts["stored_latency_reads"] + counts["harness_turns"])
    summary["requests_recorded"] = counts
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for part in ("cold_echo", "cold_deal"):
        for agent, s in summary[part].items():
            c = s["cold_start_first_event_s"]
            print(f"{part:10} {agent:20} n={c.get('n')} cold start p50={c.get('p50')} s p90={c.get('p90')} s "
                  f"max={c.get('max')} s | startup values={s['distinct_startup_nonces']}")
    for agent, s in summary["resume_echo"].items():
        print(f"resume     {agent:20} resume p50={s['resume_first_event_s'].get('p50')} s file kept={s['home_file_kept']}"
              f"/{s['sessions']} memory kept={s['process_memory_kept']}/{s['sessions']}")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
