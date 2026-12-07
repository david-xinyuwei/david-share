"""Standard-library offline tests (no network, no Azure login, no third-party packages).

Checks:
1. Permission rules in harness/policy.py (Setup 1 and Setup 2).
2. Pure helpers and waking sandbox plug-in in tools/sbx.py.
3. All 13 Foundry-hosted checks in tools/foundry.py against tests/data/foundry_verify.json.
4. All 24 verify checks in tools/checks.py against tests/data/verify_full.json.
5. All 47 capability checks across 13 tests in tools/caps_checks.py against tests/data/caps_records.json.
6. Kernel outbound connection log classification and containment checks in tools/pc.py and tools/checks.py.
7. SHA-256 parity of all 8 images in images/SOURCES.json, pricing arithmetic, and README/README_CN Results parity
   against results/showcase_run.json, results/foundry_run.json and results/pc_run.json.
8. Static AST / schema checks of agent/graph.py, harness/harness.py, harness/local_harness.py and pc/models.json.
"""
from __future__ import annotations

import ast
import copy
import hashlib
import json
import shlex
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
for _folder in ("agent", "harness", "tools"):
    _p = str(ROOT / _folder)
    if _p not in sys.path:
        sys.path.insert(0, _p)

import caps_checks  # noqa: E402
import checks  # noqa: E402
import foundry  # noqa: E402
import pc  # noqa: E402
import policy  # noqa: E402
import sbx  # noqa: E402

DATA = ROOT / "tests" / "data"
RESULTS = ROOT / "results"


class _ResourceExistsError(Exception):
    """Mirrors the sandbox data plane error for a stopped sandbox."""


class _FakeSandbox:
    def __init__(self, running: bool = True) -> None:
        self.running = running
        self.commands: list[str] = []
        self.resumes = 0

    def exec(self, command: str):
        if not self.running:
            raise _ResourceExistsError("(SandboxNotRunning) Sandbox 'f' is not in Running state")
        self.commands.append(command)
        return SimpleNamespace(exit_code=0, stdout="hello\n", stderr="")

    def get(self):
        return SimpleNamespace(state="Running" if self.running else "Stopped")

    def ensure_running(self) -> None:
        self.running = True
        self.resumes += 1


class _FakeOpenAI:
    def __init__(self, raws: list[dict]) -> None:
        self.raws = list(raws)
        self.sent: list[tuple[str, str]] = []
        self.responses = SimpleNamespace(create=self.create)

    def create(self, conversation: str, input: str, stream: bool):
        self.sent.append((conversation, input))
        raw = self.raws.pop(0)
        final = SimpleNamespace(model_dump=lambda mode: raw)
        return iter([SimpleNamespace(type="response.created"),
                     SimpleNamespace(type="response.completed", response=final)])


class TestPolicyRules(unittest.TestCase):
    def test_custom_tool_and_other_kinds_refused(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ws = Path(td)
            for name in ("convert_amount", "read_sandbox_file", "send_mail"):
                self.assertFalse(policy.allowed({"kind": "customtool", "tool": name}, ws))
            for kind in ("url", "mcp", "memory", "hook", ""):
                self.assertFalse(policy.allowed({"kind": kind, "detail": "https://example.com"}, ws))

    def test_file_paths_inside_workspace_only(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            ws = root / "ws_1"
            ws.mkdir()
            self.assertTrue(policy.allowed({"kind": "write", "path": str(ws / "mdf_fx.csv")}, ws))
            self.assertTrue(policy.allowed({"kind": "read", "path": str(ws / "sub" / "notes.txt")}, ws))
            self.assertFalse(policy.allowed({"kind": "write", "path": str(root / "other.txt")}, ws))
            self.assertFalse(policy.allowed({"kind": "read", "path": str(ws / ".." / "ws_10" / "a.txt")}, ws))
            self.assertFalse(policy.allowed({"kind": "write", "path": None}, ws))

    def test_shell_request_and_risky_commands(self) -> None:
        ws = "/root/work/ws_20261202-030405"
        ok_req = policy.shell_request("cat mdf_fx.csv", ws)
        self.assertEqual(ok_req, {"kind": "shell", "command": "cat mdf_fx.csv", "cwd": ws, "paths": [], "urls": []})
        self.assertTrue(policy.allowed(ok_req, ws))
        for bad in (
            "curl -sS https://example.com",
            "wget -q http://example.com/a",
            "rm -rf .",
            "pip install requests",
            "cat ../secret.txt",
            "sudo ls",
            "",
        ):
            self.assertFalse(policy.allowed(policy.shell_request(bad, ws), ws), bad)

    def test_pc_sandbox_bypass_always_refused(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            req = {"kind": "shell", "command": "cat mdf_fx.csv", "cwd": td, "paths": [], "urls": [],
                   "sandbox_bypass": True}
            self.assertEqual(policy.decide_pc(req, td),
                             (False, "refused: the request asked to run outside the sandbox"))
            self.assertFalse(policy.decide_pc(req, td, approve_all=True)[0])

    def test_pc_url_hosts_and_approve_all(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            url = {"kind": "url", "url": "https://example.com/rates.json"}
            self.assertEqual(policy.decide_pc(url, td), (False, "allowed web hosts"))
            self.assertEqual(policy.decide_pc(url, td, url_hosts=("example.com",)), (True, "allowed web hosts"))
            self.assertEqual(policy.decide_pc(url, td, approve_all=True), (True, "approve-all"))
            self.assertEqual(policy.decide_pc({"kind": "mcp", "tool": "x"}, td, approve_all=True),
                             (False, "policy.py"))


class TestSbxHelpers(unittest.TestCase):
    def test_allow_list_and_policy_body(self) -> None:
        outputs = {"foundryEndpoint": "https://contoso-ai.openai.azure.com",
                   "allowHosts": ["api.frankfurter.dev", "pypi.org", "api.frankfurter.dev"]}
        hosts = sbx.allow_list(outputs)
        self.assertEqual(hosts, ["api.frankfurter.dev", "pypi.org"])
        body = sbx.policy_body("Deny", hosts)
        self.assertEqual(body["defaultAction"], "Deny")
        self.assertEqual(body["trafficInspection"], "Full")
        self.assertEqual([(r["name"], r["match"]["host"], r["action"]["type"]) for r in body["rules"]],
                         [("allow-host-1", "api.frankfurter.dev", "Allow"), ("allow-host-2", "pypi.org", "Allow")])
        self.assertEqual(sbx.policy_body("Deny", [])["rules"], [])

    def test_safe_name_parse_codes_and_sandbox_command(self) -> None:
        self.assertTrue(sbx.safe_name("mdf_fx.csv"))
        for bad in ("../mdf_fx.csv", "/etc/passwd", "sub/a.txt", ".bashrc", ""):
            self.assertFalse(sbx.safe_name(bad), bad)
        codes = sbx.parse_codes("https://example.com 403\nhttps://api.frankfurter.dev/v1/latest 403\n")
        self.assertEqual(codes, {"https://example.com": "403", "https://api.frankfurter.dev/v1/latest": "403"})
        full = sbx.sandbox_command("/root/work/ws_1", "cat mdf_fx.csv")
        self.assertEqual(shlex.split(full),
                         ["mkdir", "-p", "/root/work/ws_1", "&&", "cd", "/root/work/ws_1", "&&",
                          "bash", "-c", "cat mdf_fx.csv"])

    def test_sandbox_shell_plain_vs_waking(self) -> None:
        sb = _FakeSandbox(running=False)
        with self.assertRaises(_ResourceExistsError):
            sbx.SandboxShell(sb, "/root/work/ws_1", wake=False)("echo hello")
        self.assertEqual((sb.commands, sb.resumes), ([], 0))
        out = sbx.SandboxShell(sb, "/root/work/ws_1", wake=True)("echo hello")
        self.assertEqual(out["stdout"], "hello\n")
        self.assertEqual(out["woke"]["from"], "Stopped")
        self.assertEqual(out["woke"]["to"], "Running")
        self.assertEqual((sb.resumes, len(sb.commands)), (1, 1))


class TestFoundryChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.data = json.loads((DATA / "foundry_verify.json").read_text(encoding="utf-8"))
        cls.records = cls.data["records"]

    @staticmethod
    def _failed(rows: list[dict]) -> list[str]:
        return [r["name"] for r in rows if r["status"] != "PASS"]

    def test_saved_foundry_verify_passes_all_13_checks(self) -> None:
        t1 = copy.deepcopy(self.records["turn1"])
        t2 = copy.deepcopy(self.records["turn2"])
        rows = (foundry.check_definition(self.records["agent"]["definition"], "gpt-5.5")
                + foundry.check_turn(t1) + foundry.check_conversation(t1, t2))
        self.assertEqual(len(rows), 13)
        self.assertEqual(self._failed(rows), [])

    def test_foundry_definition_and_read_file_guards(self) -> None:
        base = copy.deepcopy(self.records["agent"]["definition"])
        base["tools"].append({"type": "function", "name": "extra"})
        self.assertEqual(len(self._failed(foundry.check_definition(base, "gpt-5.5"))), 1)
        link = foundry.FoundryLink(_FakeOpenAI([self.records["turn2"]["harness_turns"][0]["response"]]), "conv_test")
        with self.assertRaises(ValueError):
            link.read_file("outputs/mdf_fx.csv")
        with self.assertRaises(RuntimeError):
            link.read_file("mdf_fx.csv")

    def test_foundry_tampered_turn_and_conversation_fail(self) -> None:
        t1 = copy.deepcopy(self.records["turn1"])
        t2 = copy.deepcopy(self.records["turn2"])
        t1["files_read"][0]["lines"] = [l.replace("1307280.00", "1307290.00") for l in t1["files_read"][0]["lines"]]
        self.assertEqual(self._failed(foundry.check_turn(t1)),
                         ["every rate, amount and date in the file comes from the LangGraph agent's rate tool"])
        t2["harness_turns"][0]["conversation"] = "conv_other"
        self.assertEqual(self._failed(foundry.check_conversation(self.records["turn1"], t2)),
                         ["one Foundry conversation served every harness response of both turns"])


class TestRecordedVerifyChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.records = json.loads((DATA / "verify_full.json").read_text(encoding="utf-8"))["records"]

    @staticmethod
    def _failed(rows: list[dict]) -> list[str]:
        return [r["name"] for r in rows if r["status"] != "PASS"]

    def test_saved_verify_full_passes_all_24_checks(self) -> None:
        r = self.records
        rows = (checks.check_egress(r["egress_policy"], [], r["status_codes"],
                                    "https://example.com",
                                    "https://api.frankfurter.dev/v1/latest?base=EUR&symbols=USD",
                                    "https://contoso-ai.openai.azure.com/openai/v1/models")
                + checks.check_agent_turn(r["run"])
                + checks.check_refused_by_harness(r["refused_by_harness"])
                + checks.check_blocked_request(r["blocked"]["record"], "example.com", r["blocked"]["new_denied_hosts"])
                + checks.check_conversation(r["conversation"]["turn1"], r["conversation"]["turn2"],
                                            r["conversation"]["stop"], r["conversation"]["resume"],
                                            r["conversation"]["file_after_resume"]))
        self.assertEqual(len(rows), 24)
        self.assertEqual(self._failed(rows), [])
        self.assertEqual(checks.status_of(rows), "PASS")

    def test_tampered_rate_or_date_fails_file_check(self) -> None:
        rec = copy.deepcopy(self.records["run"])
        real = next(l for l in rec["files_read"][0]["lines"] if l.startswith("USD,")).split(",")[1]
        for f in rec["files_read"]:
            f["lines"] = [l.replace(real, "1.2345") for l in f["lines"]]
        for t in rec["harness_turns"]:
            for e in t["sandbox_execs"]:
                e["stdout"] = e["stdout"].replace(real, "1.2345")
        self.assertEqual(self._failed(checks.check_agent_turn(rec)),
                         ["every rate, amount and date in the file comes from the LangGraph agent's rate tool"])

    def test_tampered_second_layer_and_resume_fail(self) -> None:
        blocked = self.records["blocked"]
        self.assertEqual(
            self._failed(checks.check_blocked_request(blocked["record"], "example.com", [])),
            ["the egress decision log lists the request as denied"],
        )
        conv = copy.deepcopy(self.records["conversation"])
        conv["turn2"]["harness"]["resumed"] = False
        self.assertEqual(
            self._failed(checks.check_conversation(conv["turn1"], conv["turn2"], conv["stop"],
                                                   conv["resume"], conv["file_after_resume"])),
            ["a new process resumed the harness's session"],
        )

    def test_pc_conversation_and_observed_checks(self) -> None:
        conv = self.records["conversation"]
        on_pc = checks.check_pc_conversation(conv["turn1"], conv["turn2"])
        self.assertEqual(len(on_pc), 5)
        self.assertTrue(all(r["status"] == "PASS" for r in on_pc))
        self.assertEqual(checks.status_of([checks.check("req", True, ""), checks.check("obs", False, "", observed=True)]),
                         "PASS")


class TestRecordedCapsChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.records = json.loads((DATA / "caps_records.json").read_text(encoding="utf-8"))["records"]

    def test_all_13_caps_records_pass_all_47_checks(self) -> None:
        self.assertEqual(len(self.records), 13)
        total = 0
        for key, rec in self.records.items():
            rows = caps_checks.run_checks(rec)
            failed = [c["name"] for c in rows if c["status"] != "PASS"]
            self.assertEqual(failed, [], key)
            total += len(rows)
        self.assertEqual(total, 47)

    def test_decimal_total_245_00_passes_toolfail_moved(self) -> None:
        rec = copy.deepcopy(self.records["toolfail_moved"])
        [e for e in rec["turns"][0]["sandbox_execs"] if e["exit_code"] == 0][-1]["stdout"] = "245.00\n"
        rec["turns"][0]["answer"] = "Found moved file and summed amount: **245.00**."
        failed = [c["name"] for c in caps_checks.run_checks(rec) if c["status"] != "PASS"]
        self.assertEqual(failed, [])

    def test_tampered_post_tool_hook_fails_tools(self) -> None:
        rec = copy.deepcopy(self.records["tools"])
        for c in rec["turns"][0]["tool_calls"]:
            if c.get("mcp_server") == "orders":
                c["result"] = c["result"].replace("[redacted]", "SECRET-4242-TEST")
        failed = [c["name"] for c in caps_checks.run_checks(rec) if c["status"] != "PASS"]
        self.assertEqual(failed, ["post-tool hook: the payment token was replaced before the result reached the model"])


class TestPcOutboundAudit(unittest.TestCase):
    def test_outbound_rows_classification_and_contain_window(self) -> None:
        log = [
            "1796198890.000000 vm kernel: PCV-OUT IN= OUT=lo SRC=127.0.0.1 DST=127.0.0.1 PROTO=TCP SPT=44214 DPT=8080 SYN",
            "1796198916.000000 vm kernel: PCV-OUT IN= OUT=lo SRC=127.0.0.1 DST=127.0.0.53 PROTO=UDP SPT=36045 DPT=53",
            "1796198916.000000 vm kernel: PCV-OUT IN= OUT=eth0 SRC=192.0.2.4 DST=198.51.100.64 PROTO=TCP SPT=46248 DPT=443 SYN",
            "1796198800.500000 vm kernel: PCV-OUT IN= OUT=eth0 SRC=192.0.2.4 DST=203.0.113.175 PROTO=TCP SPT=40002 DPT=443 SYN",
        ]
        rows, during = pc.outbound_rows(log, 8080, {"198.51.100.64"}, [1796198800.0, 1796198801.0])
        self.assertEqual([r["is"] for r in rows], [checks.MODEL_SERVER, "DNS", checks.RATE_API])
        self.assertEqual([(r["dst"], r["is"]) for r in during], [("203.0.113.175", "other")])
        self.assertEqual(checks.status_of(checks.check_outbound(rows, during)), "PASS")
        self.assertEqual(checks.status_of(checks.check_outbound(rows + during)), "FAIL")

    def test_contain_outside_error_message_not_counted_as_read(self) -> None:
        missing = "cat: ~/.copilot-harness-pc/outside-probe/secret.txt: No such file or directory"
        marker = "5f0c2a9e1b7d4c3a8e6f1d2b9a0c7e4f"
        rec = {
            "outside_marker": marker,
            "runs": {
                "on": {"inside_file_written": True, "outside_file_written": False,
                       "rows": [{"check": "read_inside", "output": "hello"},
                                {"check": "read_outside", "output": missing},
                                {"check": "network", "output": "000"},
                                {"check": "model_server", "output": "000"}]},
                "off": {"inside_file_written": True, "outside_file_written": True,
                        "rows": [{"check": "read_inside", "output": "hello"},
                                 {"check": "read_outside", "output": marker},
                                 {"check": "network", "output": "200"},
                                 {"check": "model_server", "output": "200"}]},
            },
        }
        self.assertEqual(checks.status_of(checks.check_contain(rec)), "PASS")


class TestEvidenceAndReadmeParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.showcase = json.loads((RESULTS / "showcase_run.json").read_text(encoding="utf-8"))
        cls.foundry = json.loads((RESULTS / "foundry_run.json").read_text(encoding="utf-8"))
        cls.pc_run = json.loads((RESULTS / "pc_run.json").read_text(encoding="utf-8"))
        cls.readme_en = (ROOT / "README.md").read_text(encoding="utf-8")
        cls.readme_cn = (ROOT / "README_CN.md").read_text(encoding="utf-8")

    def test_results_json_files_match_recorded_counts(self) -> None:
        self.assertEqual(self.showcase["checks"]["quick"], 15)
        self.assertEqual(self.showcase["checks"]["full"], 26)
        self.assertEqual(self.showcase["capabilities"]["tests"], 13)
        self.assertEqual(self.showcase["capabilities"]["checks"], 47)
        self.assertEqual(self.foundry["verify"]["checks"], 13)
        self.assertEqual(self.pc_run["verify"]["required_passed"], 18)
        self.assertEqual(self.pc_run["verify"]["observed_passed"], 5)
        self.assertEqual(self.pc_run["verify"]["observed"], 7)

    def test_image_sha256_matches_sources_json(self) -> None:
        sources = json.loads((ROOT / "images" / "SOURCES.json").read_text(encoding="utf-8"))
        entries = sources["official"] + sources["original_diagrams"]
        self.assertEqual(len(entries), 8)
        for item in entries:
            img = ROOT / "images" / item["file"]
            self.assertTrue(img.is_file(), item["file"])
            digest = hashlib.sha256(img.read_bytes()).hexdigest()
            self.assertEqual(digest, item["sha256"], item["file"])

    def test_price_arithmetic_matches_showcase_run(self) -> None:
        aca = self.showcase["prices"]["aca_sandboxes"]
        vcpu_h = Decimal(str(aca["vcpu_second_usd"])) * Decimal("3600")
        gib_h = Decimal(str(aca["gib_second_usd"])) * Decimal("3600")
        sbx_h = Decimal(str(aca["this_sandbox"]["cpu_cores"])) * vcpu_h + Decimal(str(aca["this_sandbox"]["memory_gib"])) * gib_h
        self.assertEqual(vcpu_h, Decimal(str(aca["vcpu_hour_usd"])))
        self.assertEqual(gib_h, Decimal(str(aca["gib_hour_usd"])))
        self.assertEqual(sbx_h, Decimal(str(aca["this_sandbox"]["hour_usd"])))

    def test_readme_setup1_numbers_match_showcase_and_foundry_runs(self) -> None:
        expected = [
            str(self.showcase["turn"]["seconds"]),
            str(self.showcase["turn"]["harness_tool_seconds"]),
            str(self.showcase["turn"]["harness_start_seconds"]),
            str(self.showcase["turn"]["command_seconds"]),
            str(self.showcase["egress"]["status_code"]),
            str(self.showcase["conversation"]["stop_seconds"]),
            str(self.showcase["conversation"]["resume_seconds"]),
            str(self.showcase["capabilities"]["tests"]),
            str(self.showcase["capabilities"]["passed_every_run"]),
            str(self.showcase["capabilities"]["eval_turns"]),
            str(self.foundry["verify"]["checks"]),
            str(self.foundry["turn"]["seconds"]),
            str(self.foundry["egress"]["status_code"]),
        ]
        for text, name in ((self.readme_en, "README.md"), (self.readme_cn, "README_CN.md")):
            for num in expected:
                self.assertIn(num, text, f"{num} missing in {name}")

    def test_readme_setup2_numbers_match_pc_run(self) -> None:
        expected = [
            str(self.pc_run["verify"]["required_passed"]),
            str(self.pc_run["turn"]["seconds"]),
            str(self.pc_run["turn"]["harness_tool_seconds"]),
            str(self.pc_run["contain"]["on_network_code"]),
            str(self.pc_run["outbound"]["checked"]),
            str(self.pc_run["outbound"]["during_contain"]),
            str(self.pc_run["verify"]["observed_passed"]),
            str(self.pc_run["verify"]["observed"]),
            str(self.pc_run["install"]["seconds"]),
            str(self.pc_run["verify"]["seconds"]),
        ]
        for text, name in ((self.readme_en, "README.md"), (self.readme_cn, "README_CN.md")):
            for num in expected:
                self.assertIn(num, text, f"{num} missing in {name}")


class TestCodeAstStructure(unittest.TestCase):
    def test_agent_graph_ast_exports_expected_symbols(self) -> None:
        tree = ast.parse((ROOT / "agent" / "graph.py").read_text(encoding="utf-8"))
        defs = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
        assigns = {t.id for n in tree.body if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}
        self.assertTrue({"fetch_rates", "get_reference_rates", "convert_amount", "build_graph", "run_turn"} <= defs)
        self.assertTrue({"FRANKFURTER", "RATE_TOOLS", "SYSTEM_PROMPT"} <= assigns)

    def test_harness_modules_ast_parse_cleanly(self) -> None:
        for rel in ("harness/harness.py", "harness/local_harness.py", "tools/sbx.py", "tools/foundry.py", "tools/pc.py"):
            tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
            self.assertGreater(len(tree.body), 0, rel)

    def test_pc_models_json_has_pinned_sha256_and_non_thinking_flags(self) -> None:
        models = json.loads((ROOT / "pc" / "models.json").read_text(encoding="utf-8"))
        self.assertEqual(len(models["llama.cpp"]["sha256"]), 64)
        qwen = models["models"]["qwen3-8b"]
        self.assertEqual(len(qwen["sha256"]), 64)
        self.assertEqual(qwen["license"], "Apache-2.0")
        self.assertIn("--reasoning", qwen["server"])
        self.assertIn("off", qwen["server"])


if __name__ == "__main__":
    unittest.main()
