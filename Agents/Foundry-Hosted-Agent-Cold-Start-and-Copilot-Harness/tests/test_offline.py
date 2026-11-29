"""Offline tests: no Azure call, no sign-in. Run from the repository root: python -m unittest discover -s tests

They check the arithmetic of analyze.py, the redaction of publish_rows.py, the code package of deploy_agents.py,
that results/summary.json is exactly what analyze.py makes from results/rows, and that the two READMEs carry the
same tables and images. They do not prove anything about the service; the measurements do that.
"""
import importlib.util
import json
import os
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
os.environ.setdefault("FOUNDRY_PROJECT_ENDPOINT", "https://example.services.ai.azure.com/api/projects/example")

import analyze  # noqa: E402
import publish_rows  # noqa: E402

HAS_SDK = importlib.util.find_spec("azure.ai.projects") is not None


def row(agent, kind, rnd, fe, total=None, status=200, done=True, info=None):
    r = {"agent": agent, "kind": kind, "round": rnd, "start_utc": f"2026-11-28T10:00:{rnd:02d}.000+00:00",
         "http_status": status, "t_first_event_s": fe, "t_total_s": total if total is not None else fe}
    if done:
        r["terminal_type"] = "response.completed"
    if info:
        r["agent_info"] = info
    return r


class ColdStartMath(unittest.TestCase):
    def test_cold_start_is_first_event_minus_mean_warm(self):
        rows = [row("a", "cold", 1, 3.0, info={"startup_nonce": "n1", "home": "/root", "restores": 1}),
                row("a", "warm1", 1, 0.5), row("a", "warm2", 1, 0.7),
                row("a", "cold", 2, 2.0, info={"startup_nonce": "n1", "home": "/root", "restores": 1}),
                row("a", "warm1", 2, 0.6), row("a", "warm2", 2, 0.6)]
        s = analyze.cold_summary(rows)["a"]
        self.assertEqual(s["per_session_cold_start_first_event_s"], [2.4, 1.4])
        self.assertEqual(s["cold_start_first_event_s"]["p50"], 1.9)
        self.assertEqual(s["distinct_startup_nonces"], 1)
        self.assertEqual(s["sessions_cold_start_over_2s"], 1)

    def test_failed_first_request_is_listed_not_averaged(self):
        rows = [row("a", "cold", 1, None, status=400, done=False), row("a", "cold", 2, 1.5),
                row("a", "warm1", 2, 0.5), row("a", "warm2", 2, 0.5)]
        s = analyze.cold_summary(rows)["a"]
        self.assertEqual(s["failed_first_requests"], [{"round": 1, "status": 400}])
        self.assertEqual(s["cold_start_first_event_s"]["n"], 1)

    def test_two_cold_rows_in_one_round_fail(self):
        with self.assertRaises(SystemExit):
            analyze.cold_summary([row("a", "cold", 1, 1.0), row("a", "cold", 1, 1.1)])

    def test_percentile_interpolates(self):
        self.assertEqual(analyze.pct([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 0.9), 9.1)


class ResumeAndHeaders(unittest.TestCase):
    def test_resume_counts_what_survived(self):
        before = {"agent": "a", "kind": "read_before_idle", "idx": 0, "token": "t", "start_utc": "2026-11-28T14:10:00+00:00",
                  "t_total_s": 0.5, "agent_info": {"startup_nonce": "n", "startup_wall": 1.0, "pid": 7, "proc_uptime_s": 30}}
        res = {"agent": "a", "kind": "resume", "idx": 0, "token": "t", "start_utc": "2026-11-28T14:15:30.500+00:00",
               "t_first_event_s": 2.0, "t_total_s": 2.0,
               "agent_info": {"file_token": "t", "memory_token": None, "startup_nonce": "n", "startup_wall": 1.0,
                              "pid": 7, "proc_uptime_s": 2.0}}
        s = analyze.resume_summary([before, res])["a"]
        self.assertEqual((s["home_file_kept"], s["process_memory_kept"], s["same_process_as_before"],
                          s["same_startup_value_as_before"], s["idle_wall_s"]["p50"]), (1, 0, 0, 1, 330.0))

    def test_latency_headers_grouped_by_start_type(self):
        r = {"agent": "a", "kind": "cold", "http_status": 200, "t_first_event_s": 1.2,
             "latency_headers": {"x-ms-debug-latency-session-start-type": "cold",
                                 "x-ms-debug-latency-infra-setup-ms": "500",
                                 "x-ms-debug-latency-container-readiness-ms": "80"}}
        s = analyze.latency_summary([r])["a"]["cold"]
        self.assertEqual((s["requests"], s["infra_setup_ms"]["p50"], s["container_readiness_ms"]["p50"]), (1, 500, 80))

    def test_harness_resume_uptime(self):
        probe = {"label": "scenario_probe", "start_utc": "2026-11-28T14:11:00+00:00", "output_text": "57.0 45.8\nhost",
                 "timeline": [], "t_first_event_s": 0.6, "t_total_s": 3.3}
        later = {"label": "resume1", "start_utc": "2026-11-28T14:31:00+00:00", "output_text": "Northwind\n199.2 187.4\nhost",
                 "timeline": [], "t_first_event_s": 4.7, "t_total_s": 8.6}
        rebooted = dict(later, label="resume2", output_text="Northwind\n12.0 10.0\nhost")
        s = analyze.harness_summary([probe, later, rebooted])
        self.assertEqual((s["resume1"]["uptime_reset"], s["resume1"]["sandbox_uptime_gain_s"],
                          s["resume1"]["wall_seconds_since_scenario_probe"]), (False, 142.2, 1200.0))
        self.assertTrue(s["resume2"]["uptime_reset"])
        self.assertTrue(s["resume1"]["note_file_shown"])

    def test_persist_conversation(self):
        out = "```text\n16.17 7.54\n14:59:49\ndrwxr-xr-x 5 root root 4096 14:59:47 .\n" \
              "drwxr-xr-x 2 root root 4096 14:03:46 data\ndrwxr-xr-x 2 root root 4096 14:03:46 outputs\n```"
        write = {"label": "persist1_write", "start_utc": "2026-11-28T14:59:41+00:00", "http_status": 200,
                 "conversation_created_utc": "2026-11-28T14:59:39+00:00", "token": "abc", "output_text": out,
                 "latency_headers": {"x-ms-debug-latency-session-start-type": "cold",
                                     "x-ms-debug-latency-container-readiness-ms": "131"}}
        resume = {"label": "persist1_resume", "start_utc": "2026-11-28T15:10:41+00:00", "http_status": 200, "token": "abc",
                  "output_text": "abc\n150.5 100.0\n15:10:47\n"}
        d = analyze.persist_summary([write, resume])[0]
        self.assertEqual((d["write"]["data_dir_time"], d["write"]["container_readiness_ms"], d["write"]["session_start_type"]),
                         ("14:03:46", 131, "cold"))
        self.assertEqual((d["seconds_from_conversation_create_to_first_shell"], d["sandbox_booted_before_conversation_s"]),
                         (10.0, 6.2))
        self.assertEqual((d["resume"]["token_shown"], d["uptime_gain_over_idle_s"], d["uptime_reset"], d["idle_wall_s"]),
                         (True, 134.33, False, 660.0))


    def test_idle_periods_and_background_process(self):
        start = {"label": "procs1_start", "start_utc": "2026-11-28T15:12:15+00:00", "t_total_s": 10.0,
                 "output_text": "/bin/bash: line 1: ps: command not found\n15.43 6.90\n"}
        resume = {"label": "procs1_resume", "start_utc": "2026-11-28T15:19:38+00:00", "t_total_s": 12.0,
                  "terminal_type": "response.completed", "t_first_event_s": 8.0,
                  "output_text": "/bin/bash: line 1: ps: command not found\nPROCESS_GONE\n150.12 140.76\n"}
        check = {"label": "procs1_check", "start_utc": "2026-11-28T15:24:13+00:00", "t_total_s": 7.7,
                 "terminal_type": "response.completed", "t_first_event_s": 4.5,
                 "output_text": "ALIVE 360 sleep 1000000\n348.57 338.20\n",
                 "latency_headers": {"x-ms-debug-latency-session-start-type": "resume"}}
        periods = analyze.idle_periods([start, resume, check])
        self.assertEqual([(p["label"], p["idle_wall_s"], p["uptime_gain_s"], p["process"]) for p in periods],
                         [("procs1_check", 263.0, 198.45, "alive"), ("procs1_resume", 433.0, 134.69, None)])
        procs = analyze.procs_summary([start, resume, check])[0]
        self.assertEqual((procs["start"]["process"], procs["resume"]["process"], procs["check"]["process"]),
                         ("check_failed", "check_failed", "alive"))


class NewConnection(unittest.TestCase):
    def test_first_request_of_a_run_and_after_a_pause(self):
        t = lambda s: f"2026-11-28T14:{s // 60:02d}:{s % 60:02d}.000+00:00"
        hosted = [{"agent": "a", "kind": "cold", "start_utc": t(0), "t_total_s": 5.0},
                  {"agent": "a", "kind": "warm1", "start_utc": t(7), "t_total_s": 0.5},
                  {"agent": "a", "kind": "resume", "start_utc": t(400), "t_total_s": 3.0},
                  {"agent": "a", "kind": "status_after_idle", "at_utc": t(1000)},
                  {"agent": "a", "kind": "resume", "start_utc": t(1001), "t_total_s": 3.0}]
        analyze.mark_new_connection(hosted)
        self.assertEqual([r.get("new_connection") for r in hosted], [True, False, True, None, False])
        self.assertEqual(hosted[2]["pause_before_s"], 392.5)
        harness = [{"label": "persist1_write", "start_utc": t(0), "t_total_s": 9.0},
                   {"label": "persist1_resume", "start_utc": t(609), "t_total_s": 9.0},
                   {"label": "persist1_warm", "start_utc": t(620), "t_total_s": 2.0},
                   {"label": "resume1_after_20min", "start_utc": t(1800), "t_total_s": 8.0}]
        analyze.mark_new_connection(harness, analyze.harness_run)
        self.assertEqual([r["new_connection"] for r in harness], [False, True, False, True])

    def test_new_connection_kept_out_of_cold_start(self):
        rows = [row("a", "cold", 1, 6.0), row("a", "warm1", 1, 0.5), row("a", "warm2", 1, 0.5),
                row("a", "cold", 2, 3.0), row("a", "warm1", 2, 0.5), row("a", "warm2", 2, 0.5)]
        rows[0]["new_connection"] = True
        s = analyze.cold_summary(rows)["a"]
        self.assertEqual((s["sessions"], s["sessions_measured"], s["cold_start_first_event_s"]["max"]), (2, 1, 2.5))
        self.assertEqual(s["new_connection_first_requests"],
                         [{"round": 1, "first_event_s": 6.0, "cold_start_first_event_s": 5.5}])

    def test_connection_probe(self):
        g = lambda t, new: {"t_s": t, "new_socket": new, "status": 200}
        rows = [{"kind": "handshake", "dns_ms": 10.0, "tcp_ms": 280.0, "tls_ms": 650.0, "tls_version": "TLSv1.3"},
                {"kind": "pair", "first": g(2.1, True), "second": g(0.4, False)},
                {"kind": "pause", "pause_s": 300, "idle_s": 300.1, "before": g(2.0, True), "after": g(2.2, True)},
                {"kind": "pause", "pause_s": 180, "idle_s": 180.0, "before": g(2.0, True), "after": g(0.4, False)}]
        p = analyze.probe_summary(rows)
        self.assertEqual((p["tcp_plus_tls_ms"]["p50"], p["get_on_new_socket_s"]["p50"], p["get_on_same_socket_s"]["p50"],
                          p["gets"], p["longest_idle_connection_kept_s"], p["shortest_idle_connection_reopened_s"]),
                         (930.0, 2.1, 0.4, 6, 180.0, 300.1))
        self.assertEqual([x["pause_s"] for x in p["after_pause"]], [180, 300])


class Publish(unittest.TestCase):
    def test_ids_removed_fields_kept(self):
        r = {"agent": "a", "kind": "cold", "sent_session_id": "x", "headers": {"x-agent-session-id": "y"},
             "response_id": "caresp_abcdefghijklmnop", "t_first_event_s": 1.0,
             "agent_info": {"host": "h", "startup_nonce": "n"},
             "error_body": "fail [Request ID: 421b341994b6a6fa30870fa287a546b7]",
             "timeline": [{"event": "done", "item_type": "openapi_call", "name": "x",
                           "item": json.dumps({"id": "oa_0173aed487c8e8a300xyz", "call_id": "call_ABCDEFGHIJKLMNOP",
                                               "type": "openapi_call", "name": "x", "status": "completed"})}]}
        c = publish_rows.clean_row(r)
        text = json.dumps(c)
        for gone in ("sent_session_id", "x-agent-session-id", "caresp_abcdefghijklmnop", "421b3419", "call_ABCDEFGHIJKLMNOP",
                     '"host"'):
            self.assertNotIn(gone, text)
        self.assertEqual((c["t_first_event_s"], c["agent_info"]["startup_nonce"]), (1.0, "n"))


@unittest.skipUnless(HAS_SDK, "azure-ai-projects is not installed")
class CodePackage(unittest.TestCase):
    def test_zip_is_deterministic_and_honours_agentignore(self):
        import deploy_agents
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "agent"
            (src / "tests").mkdir(parents=True)
            (src / "main.py").write_text("print(1)\n")
            (src / "tests" / "t.py").write_text("x\n")
            (src / ".agentignore").write_text("tests/\n")
            a, files = deploy_agents.build_zip(src, Path(d) / "a.zip")
            b, _ = deploy_agents.build_zip(src, Path(d) / "b.zip")
            self.assertEqual(a, b)
            self.assertEqual(files, ["main.py"])
            self.assertEqual(zipfile.ZipFile(Path(d) / "a.zip").namelist(), ["main.py"])

    def test_probe_agent_package_is_the_one_deployed(self):
        import deploy_agents
        deployed = json.loads((REPO / "results" / "rows" / "deploy.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as d:
            sha, _ = deploy_agents.build_zip(REPO / "agents" / "echo_state", Path(d) / "p.zip")
        self.assertEqual(sha, deployed["ha-echo-on"]["code_sha256"])


class PublishedResults(unittest.TestCase):
    def test_summary_is_what_analyze_makes_from_rows(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "summary.json"
            sys.argv = ["analyze.py", str(REPO / "results" / "rows"), str(out)]
            analyze.main()
            self.assertEqual(json.loads(out.read_text(encoding="utf-8")),
                             json.loads((REPO / "results" / "summary.json").read_text(encoding="utf-8")))

    def test_missing_rows_file_fails(self):
        with tempfile.TemporaryDirectory() as d:
            sys.argv = ["analyze.py", d, str(Path(d) / "s.json")]
            with self.assertRaises(SystemExit):
                analyze.main()

    def test_no_identifiers_in_published_rows(self):
        bad = re.compile(r"/subscriptions/[0-9a-f-]{36}|onmicrosoft\.com|\[Request ID: [0-9a-f]")
        for f in (REPO / "results").rglob("*.json*"):
            self.assertIsNone(bad.search(f.read_text(encoding="utf-8")), f.name)


class Pages(unittest.TestCase):
    def test_both_languages_have_the_same_tables_and_images(self):
        for en, zh in (("README.md", "README_CN.md"), ("docs/RESULTS.md", "docs/RESULTS_CN.md"),
                       ("docs/TESTING.md", "docs/TESTING_CN.md")):
            a, b = (REPO / en).read_text(encoding="utf-8"), (REPO / zh).read_text(encoding="utf-8")
            imgs = lambda t: [re.sub(r"-(en|zh)\.png$", ".png", m) for m in re.findall(r'src="([^"]+)"', t)]
            self.assertEqual(imgs(a), imgs(b), en)
            tables = lambda t: len(re.findall(r"^\|[-| ]+\|$", t, re.M))
            self.assertEqual(tables(a), tables(b), en)

    def test_local_links_resolve(self):
        for page in ("README.md", "README_CN.md", "docs/RESULTS.md", "docs/RESULTS_CN.md", "docs/TESTING.md",
                     "docs/TESTING_CN.md", "NOTICE.md"):
            p = REPO / page
            text = p.read_text(encoding="utf-8")
            for link in re.findall(r'\]\(([^)#\s]+)(?:#[^)]*)?\)|src="([^"]+)"', text):
                target = link[0] or link[1]
                if re.match(r"https?://", target):
                    continue
                self.assertTrue((p.parent / target).exists(), f"{page}: {target}")


if __name__ == "__main__":
    unittest.main()
