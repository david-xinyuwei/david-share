"""Offline tests: no Azure sign-in, no Azure package and no network needed.

python -m unittest discover -s tests -v
"""
import hashlib
import importlib.util
import json
import re
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_results  # noqa: E402
import common  # noqa: E402
import perf  # noqa: E402

SUMMARY = json.loads((ROOT / "results" / "summary.json").read_text(encoding="utf-8"))
FACTS = json.loads((ROOT / "results" / "official_facts.json").read_text(encoding="utf-8"))
PAGES = {"en": ["README.md", "docs/RESULTS.md", "docs/TESTING.md"], "zh": ["README_CN.md", "docs/RESULTS_CN.md", "docs/TESTING_CN.md"]}


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def load(path, stubs):
    """Import one file with stand-ins for packages that are only installed in the container image or in the test environment."""
    with mock.patch.dict(sys.modules, stubs):
        spec = importlib.util.spec_from_file_location(path.stem + "_under_test", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return module


def stand_in(*names):
    out = {}
    for name in names:
        out[name] = mock.MagicMock(name=name)
    return out


class Worker(unittest.TestCase):
    """The example of the whole test: every step counts in memory and in a file, so a restart shows what was kept."""

    def start(self, home):
        host = types.ModuleType("azure.ai.agentserver.invocations")
        host.InvocationAgentServerHost = type("Host", (), {"invoke_handler": lambda self, f: f})
        stubs = {**stand_in("azure", "azure.ai", "azure.ai.agentserver", "starlette", "starlette.requests", "starlette.responses"), "azure.ai.agentserver.invocations": host}
        with mock.patch.dict("os.environ", {"HOME": home}):
            return load(ROOT / "worker" / "main.py", stubs)

    def test_three_steps_count_in_memory_and_in_the_file(self):
        with tempfile.TemporaryDirectory() as home, mock.patch("builtins.print"):
            app = self.start(home)
            for _ in range(3):
                app.step("test")
            self.assertEqual((app.status()["steps_in_memory"], app.status()["steps_on_disk"]), (3, 3))

    def test_a_new_process_starts_at_zero_in_memory_and_keeps_the_file(self):
        with tempfile.TemporaryDirectory() as home, mock.patch("builtins.print"):
            app = self.start(home)
            for _ in range(3):
                app.step("test")
            again = self.start(home)
            self.assertEqual((again.status()["steps_in_memory"], again.status()["steps_on_disk"]), (0, 3))

    def test_the_two_images_install_the_same_library_versions(self):
        self.assertEqual(read("worker/requirements.txt"), read("worker_job/requirements.txt"))


class Requests(unittest.TestCase):
    CFG = {"project": "https://a.example/api/projects/p", "group": "https://m.example/g", "agents": {"plain": "x-plain", "snapshot": "x-snap", "job": "x-job"},
           "clientAddresses": [f"203.0.113.{n}" for n in range(1, 24)], "tenant": "t", "groupIdentity": "o", "disk": "d", "snapshot": "s", "prefix": "x"}

    def sent(self, call):
        seen = {}

        def fake(method, url, body=None, headers=None):
            seen.update(method=method, url=url, body=body, headers=headers)
            return 200, b"{}", {}
        with mock.patch.object(common, "http_call", fake), mock.patch.object(common, "token", lambda r: f"token for {r}"), mock.patch.object(common, "settings", lambda: self.CFG):
            call()
        return seen

    def test_hosted_calls_go_to_the_project_with_the_preview_header(self):
        r = self.sent(lambda: common.hosted("POST", "x-plain/endpoint/sessions/s1:stop"))
        self.assertEqual(r["url"], "https://a.example/api/projects/p/agents/x-plain/endpoint/sessions/s1:stop?api-version=v1")
        self.assertEqual((r["headers"]["Foundry-Features"], r["headers"]["Authorization"], r["body"]), ("SessionCompute=V1Preview", "Bearer token for https://ai.azure.com", b""))

    def test_aca_calls_go_to_the_group_with_their_own_token(self):
        r = self.sent(lambda: common.aca("GET", "sandboxes?limit=5"))
        self.assertEqual(r["url"], "https://m.example/g/sandboxes?limit=5&api-version=2026-09-01-preview")
        self.assertEqual((r["headers"]["Authorization"], r["body"]), ("Bearer token for https://dynamicsessions.io", None))

    def test_an_answer_that_is_not_2xx_raises_with_its_status(self):
        with self.assertRaisesRegex(RuntimeError, "HTTP 429 slow down"):
            common.ok((429, b"slow down", {}))

    def test_missing_settings_name_the_command_that_writes_them(self):
        with mock.patch.object(common, "SETTINGS", ROOT / "no-such-file.json"), self.assertRaisesRegex(SystemExit, "scripts/setup.py"):
            common.settings()

    def test_the_port_lets_in_only_the_client_addresses(self):
        with mock.patch.object(perf, "cfg", self.CFG, create=True):
            p = perf.port()
        rules = p["ipAccessControl"]["rules"]
        self.assertEqual((p["ipAccessControl"]["defaultAction"], p["activationMode"], [len(r["sourceCidrs"]) for r in rules]), ("Deny", "OnDemand", [10, 10, 3]))
        self.assertEqual(rules[0]["sourceCidrs"][0], "203.0.113.1/32")

    def test_the_guarded_port_takes_one_identity_and_no_anonymous_call(self):
        with mock.patch.object(perf, "cfg", self.CFG, create=True):
            auth = perf.port(entra=True)["auth"]
        self.assertEqual(auth, {"anonymous": False, "entraId": {"enabled": True, "tenantIds": ["t"], "objectIds": ["o"]}})


class Bursts(unittest.TestCase):
    def refuse(self, times, error="HTTP 429 busy"):
        left = [times]

        def call():
            if left[0]:
                left[0] -= 1
                raise RuntimeError(error)
            return "done"
        return call

    def test_a_refusal_is_repeated_and_counted(self):
        refused = []
        with mock.patch.object(perf, "args", types.SimpleNamespace(no_retry=False), create=True):
            self.assertEqual((perf.again(self.refuse(3), refused, pause=0), len(refused)), ("done", 3))

    def test_without_retry_the_refusal_is_a_failure(self):
        with mock.patch.object(perf, "args", types.SimpleNamespace(no_retry=True), create=True), self.assertRaisesRegex(RuntimeError, "429"):
            perf.again(self.refuse(1), [], pause=0)

    def test_another_error_is_never_repeated(self):
        with mock.patch.object(perf, "args", types.SimpleNamespace(no_retry=False), create=True), self.assertRaisesRegex(RuntimeError, "500"):
            perf.again(self.refuse(1, "HTTP 500"), [], pause=0)


class Lifecycle(unittest.TestCase):
    def setUp(self):
        names = ("azure", "azure.ai", "azure.ai.projects", "azure.ai.projects.models", "azure.containerapps", "azure.containerapps.sandbox", "azure.identity")
        self.m = load(ROOT / "scripts" / "lifecycle.py", stand_in(*names))

    def test_the_longest_pause_separates_the_step_before_and_after(self):
        rows = [{"at": 100 + n, "step": n, "pid": 7} for n in range(1, 4)] + [{"at": 160 + n, "step": n, "pid": 7} for n in range(4, 6)]
        self.assertEqual(self.m.longest_gap(rows), {"pause_s": 61, "step_before": 3, "step_after": 4, "same_process": True})

    def test_a_new_process_after_the_pause_is_seen(self):
        self.assertFalse(self.m.longest_gap([{"at": 1, "step": 1, "pid": 5}, {"at": 60, "step": 1, "pid": 9}])["same_process"])

    def test_the_stop_is_the_last_tick_before_the_gap(self):
        self.assertEqual(self.m.stopped_after("1000 1001 1002 1200 1201", 990), 12)


class Results(unittest.TestCase):
    def test_the_summary_is_rebuilt_from_the_records(self):
        self.assertEqual(json.dumps(build_results.published(), indent=1, ensure_ascii=False) + "\n", read("results/summary.json"))

    def test_a_changed_record_changes_the_summary(self):
        rows = build_results.jsonl(ROOT / "results" / "raw" / "speed.jsonl")
        changed = [{**r, "ms": r["ms"] * 2} if r["op"] == "run a command (echo)" and r["side"] == "aca" else r for r in rows]
        self.assertNotEqual(build_results.speed(changed)["run a command (echo)"]["aca"], SUMMARY["speed"]["run a command (echo)"]["aca"])

    def test_the_warm_up_round_is_left_out_and_every_planned_run_is_there(self):
        n = {op: (s["hosted"]["n"], s["aca"]["n"]) for op, s in SUMMARY["speed"].items()}
        self.assertEqual((n["new instance to first answer"], n["run a command (echo)"], n["upload 45 MB"], n["delete"]), ((20, 20), (50, 50), (6, 6), (40, 40)))
        self.assertEqual(sum(s[side]["failed"] for s in SUMMARY["speed"].values() for side in s), 0)

    def test_your_own_run_gets_a_report_beside_the_published_numbers(self):
        with tempfile.TemporaryDirectory() as d:
            row = {"side": "hosted", "i": 0, "ms": 100.0, "ok": True}
            (Path(d) / "perf.jsonl").write_text("\n".join(json.dumps({**row, "op": "stop", "side": s}) for s in ("hosted", "aca")), encoding="utf-8")
            text = build_results.report(Path(d)).read_text(encoding="utf-8")
        self.assertIn("| stop | 100 (100–100), n=1 | 1,297 (1,033–3,212), n=20 |", text)

    def test_an_empty_folder_is_refused(self):
        with tempfile.TemporaryDirectory() as d, self.assertRaisesRegex(SystemExit, "run step 4 or step 5 first"):
            build_results.report(Path(d))


class Pages(unittest.TestCase):
    def tables(self, text):
        """Only the numbers of every table, so that both languages can be compared."""
        out, block = [], []
        for line in text.splitlines() + [""]:
            if line.startswith("|"):
                block.append(re.findall(r"\d[\d,.]*\d|\d", re.sub(r"\]\([^)]*\)", "]", line)))
            elif block:
                out.append(block)
                block = []
        return out

    def test_the_headline_numbers_come_from_the_summary(self):
        s, text = SUMMARY["speed"], read("README.md").split("## Results", 1)[1]
        sec = lambda op, side: f"{s[op][side]['median_ms'] / 1000:.2f} s"
        for op in ("new instance to first answer", "new instance to first answer, memory snapshot", "stopped, a request wakes it"):
            for side in ("hosted", "aca"):
                self.assertIn(sec(op, side), text, op)
        for op in ("run a command (echo)", "request to the application, Entra token checked"):
            for side in ("hosted", "aca"):
                self.assertIn(f"{s[op][side]['median_ms']:.0f} ms", text, op)

    def test_both_languages_have_the_same_numbers_in_the_same_tables(self):
        for en, zh in zip(PAGES["en"], PAGES["zh"]):
            a, b = self.tables(read(en)), self.tables(read(zh))
            self.assertEqual([len(t) for t in a], [len(t) for t in b], en)
            for ta, tb in zip(a, b):
                for ra, rb in zip(ta, tb):
                    self.assertEqual(sorted(ra), sorted(rb), f"{en} against {zh}")

    def test_both_languages_run_the_same_commands(self):
        blocks = lambda name: re.findall(r"```(?:powershell|python|json|http)\n(.*?)```", read(name), re.S)
        for en, zh in zip(PAGES["en"], PAGES["zh"]):
            self.assertEqual(blocks(en), blocks(zh), en)

    def test_every_local_link_and_picture_exists(self):
        for name in sum(PAGES.values(), []):
            text, folder = read(name), (ROOT / name).parent
            for target in re.findall(r"\]\((?!https?://|#|mailto:)([^)#\s]+)", text) + re.findall(r'<img src="([^"]+)"', text):
                self.assertTrue((folder / target).exists() or target.startswith("../"), f"{name}: {target}")

    def test_every_picture_is_in_the_ledger_with_its_hash(self):
        ledger = {x["file"]: x for x in json.loads(read("images/SOURCES.json"))}
        self.assertEqual(set(ledger), {f"images/{p.name}" for p in (ROOT / "images").glob("*.png")})
        for file, x in ledger.items():
            self.assertEqual(hashlib.sha256((ROOT / file).read_bytes()).hexdigest(), x["sha256"], file)

    def test_prices_and_limits_come_from_the_fact_file(self):
        text = read("README.md")
        for value in (f"{FACTS['hosted_agent']['price_usd_per_hour']['one_vcpu_two_GiB']} USD", f"{FACTS['aca_sandboxes']['price_usd']['one_vcpu_two_GiB_per_hour']} USD",
                      f"{FACTS['hosted_agent']['concurrent_sessions']['value']:,} sessions", f"{FACTS['aca_sandboxes']['concurrent_active_cores']['value']} cores"):
            self.assertIn(value, text)

    def test_nothing_private_is_in_the_repository(self):
        guid = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
        known = {"7f951dda-4ed3-4680-a7ca-43fe172d538d", "53ca6127-db72-4b80-b1b0-d745d6d5456d", "c24cf47c-5077-412d-a19c-45202126392c", "d8734a1a-bcf5-4871-ab79-ddfed898b641"}  # three Azure role definitions, one public deck
        for f in ROOT.rglob("*"):
            if f.is_file() and f.suffix not in (".png", ".pyc") and not {"runs", ".venv", "__pycache__"} & set(f.parts) and f.name != "settings.json":
                text = f.read_text(encoding="utf-8")
                self.assertEqual(set(re.findall(guid, text)) - known, set(), f.name)
                self.assertNotRegex(text, r"(?i)[A-Z]:\\\\?Users|onmicrosoft\.com|/subscriptions/[0-9a-f]{8}", f.name)


if __name__ == "__main__":
    unittest.main()
