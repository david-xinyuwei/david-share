"""Standard-library offline tests (no network, no Azure login, no third-party packages).

Checks:
1. Pure response-checking logic in tools/harness.py against the recorded verify.ps1 fixtures under tests/data/.
2. Arithmetic and README parity against results/showcase_run.json and image hashes in images/SOURCES.json.
3. Static structure (AST / text) of agent/server.py, agent/graph.py, and infra/main.bicep.
"""
from __future__ import annotations

import ast
import copy
import hashlib
import json
import sys
import unittest
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import harness  # noqa: E402

DATA = ROOT / "tests" / "data"


class TestHarnessChecks(unittest.TestCase):
    def setUp(self) -> None:
        self.response = json.loads((DATA / "harness_response.json").read_text(encoding="utf-8"))["response"]
        self.records = harness.log_records((DATA / "container_log.txt").read_text(encoding="utf-8"))

    @staticmethod
    def _by_name(checks: list[dict]) -> dict[str, str]:
        return {c["name"]: c["status"] for c in checks}

    def test_recorded_response_passes_every_check(self) -> None:
        checks = harness.check_response(self.response, self.records)
        self.assertEqual(len(checks), 6)
        self.assertTrue(all(c["status"] == "PASS" for c in checks), checks)

    def test_a2a_call_is_read_from_the_mcp_call_item(self) -> None:
        calls = harness.a2a_calls(self.response)
        self.assertEqual(len(calls), 1)
        self.assertTrue(calls[0]["name"].endswith("___SendMessage"))
        self.assertEqual(calls[0]["status"], "completed")
        self.assertTrue(calls[0]["sent"])
        self.assertIsNotNone(harness.DATE.search(calls[0]["received"]))

    def test_rate_that_fx_desk_never_sent_fails(self) -> None:
        response = copy.deepcopy(self.response)
        usd = next(r for r in harness.csv_rows(harness.final_text(response)) if r["currency"] == "USD")
        old, new = f"USD,{usd['rate']},", "USD,9.9999,"
        for item in response["output"]:
            for c in item.get("content") or []:
                c["text"] = c["text"].replace(old, new)
            if item["type"] == "shell_call_output":
                for part in item["output"]:
                    part["stdout"] = part["stdout"].replace(old, new)
        checks = harness.check_response(response, self.records)
        failed = [c for c in checks if c["status"] == "FAIL"]
        self.assertEqual([c["name"] for c in failed], ["every rate, amount and date in the file comes from the A2A answer"])
        self.assertIn("USD rate 9.9999", failed[0]["detail"])

    def test_without_an_a2a_call_the_checks_fail(self) -> None:
        response = copy.deepcopy(self.response)
        response["output"] = [o for o in response["output"] if o["type"] != "mcp_call"]
        got = self._by_name(harness.check_response(response))
        self.assertEqual(got["harness called FX Desk through the A2A tool"], "FAIL")
        self.assertEqual(got["FX Desk answered with a rate date"], "FAIL")
        self.assertEqual(got["every rate, amount and date in the file comes from the A2A answer"], "FAIL")

    def test_a_failed_a2a_call_does_not_count(self) -> None:
        response = copy.deepcopy(self.response)
        for o in response["output"]:
            if o["type"] == "mcp_call":
                o["status"] = "failed"
        self.assertEqual(
            self._by_name(harness.check_response(response))["harness called FX Desk through the A2A tool"],
            "FAIL",
        )

    def test_container_record_of_another_call_fails(self) -> None:
        records = copy.deepcopy(self.records)
        for r in records:
            r["answer"] = "EUR 1 converts to USD 1.10."
        self.assertEqual(
            self._by_name(harness.check_response(self.response, records))["the container logged the same A2A call"],
            "FAIL",
        )

    def test_without_container_records_the_log_check_is_skipped(self) -> None:
        self.assertEqual(len(harness.check_response(self.response)), 5)

    def test_numbers_and_dates_in_free_text(self) -> None:
        self.assertTrue(
            {Decimal("1314840.00"), Decimal("1.0957"), Decimal("7.2912")}
            <= harness.numbers_in("USD 1,314,840.00 at 1.0957,7.2912")
        )
        self.assertEqual(harness.DATE.findall("根据2026-11-27的欧洲央行参考汇率"), ["2026-11-27"])
        self.assertEqual(
            harness.csv_rows("x\ncurrency,rate,amount,rate_date\nUSD,1.0957,1314840.00,2026-11-27\n```"),
            [{"currency": "USD", "rate": "1.0957", "amount": "1314840.00", "rate_date": "2026-11-27"}],
        )

    def test_file_rows_are_found_in_the_shell_output_when_the_answer_omits_them(self) -> None:
        response = copy.deepcopy(self.response)
        for item in response["output"]:
            for c in item.get("content") or []:
                c["text"] = c["text"].replace(harness.CSV_HEADER, "(table omitted)")
        self.assertEqual(harness.csv_rows(harness.final_text(response)), [])
        got = self._by_name(harness.check_response(response))
        self.assertEqual(got["file printed with USD and CNY rows"], "PASS")


class TestEvidenceParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.showcase = json.loads((ROOT / "results" / "showcase_run.json").read_text(encoding="utf-8"))
        cls.readme_en = (ROOT / "README.md").read_text(encoding="utf-8")
        cls.readme_cn = (ROOT / "README_CN.md").read_text(encoding="utf-8")

    def test_showcase_arithmetic_is_consistent(self) -> None:
        portal = self.showcase["portal_turn"]
        eur = Decimal(str(portal["amount_eur"]))
        for row in portal["rows"]:
            expected = (eur * Decimal(str(row["rate"]))).quantize(Decimal("0.01"))
            actual = Decimal(str(row["amount"])).quantize(Decimal("0.01"))
            self.assertEqual(actual, expected, row)

        trace = portal["trace"]
        chat_sum = sum(Decimal(str(s["duration_s"])) for s in trace["steps"] if s["name"] == "chat gpt-5.5")
        self.assertEqual(chat_sum, Decimal(str(trace["model_calls_total_s"])))
        outside_ms = int(Decimal(str(trace["a2a_span_s"])) * 1000) - portal["langgraph_log"]["elapsed_ms"]
        self.assertEqual(outside_ms, trace["a2a_outside_langgraph_ms"])

        verify = self.showcase["verify_turn"]
        self.assertEqual(verify["input_tokens"] + verify["output_tokens"], verify["total_tokens"])

    def test_readme_pages_quote_showcase_numbers(self) -> None:
        portal = self.showcase["portal_turn"]
        trace = portal["trace"]
        verify = self.showcase["verify_turn"]
        required_tokens = [
            "1.0957",
            "1,314,840.00",
            "7.2912",
            "8,749,440.00",
            "2026-11-27",
            str(trace["root_s"]),
            str(trace["a2a_span_s"]),
            f"{portal['langgraph_log']['elapsed_ms']:,}",
            str(trace["model_calls_total_s"]),
            str(trace["a2a_outside_langgraph_ms"]),
            f"{verify['input_tokens']:,}",
            f"{verify['cached_input_tokens']:,}",
            str(verify["output_tokens"]),
        ]
        for page_name, text in (("README.md", self.readme_en), ("README_CN.md", self.readme_cn)):
            for token in required_tokens:
                self.assertIn(token, text, f"{token} missing in {page_name}")

    def test_image_sources_exist_and_match_sha256(self) -> None:
        sources = json.loads((ROOT / "images" / "SOURCES.json").read_text(encoding="utf-8"))
        entries = list(sources.get("official", [])) + list(sources.get("screenshots", []))
        self.assertGreaterEqual(len(entries), 5)
        for entry in entries:
            img = ROOT / "images" / entry["file"]
            self.assertTrue(img.is_file(), f"missing image {img}")
            digest = hashlib.sha256(img.read_bytes()).hexdigest()
            self.assertEqual(digest, entry["sha256"], f"sha256 mismatch for {entry['file']}")

    def test_verify_fixture_matches_showcase_record(self) -> None:
        records = harness.log_records((DATA / "container_log.txt").read_text(encoding="utf-8"))
        self.assertEqual(len(records), 1)
        expected = self.showcase["verify_turn"]["langgraph_log"]
        self.assertEqual(records[0]["elapsed_ms"], expected["elapsed_ms"])
        self.assertEqual(records[0]["query"], expected["query"])
        self.assertEqual(records[0]["answer"], expected["answer"])


class TestCodeAndTemplateStructure(unittest.TestCase):
    def test_server_ast_exposes_a2a_and_bearer_guard(self) -> None:
        tree = ast.parse((ROOT / "agent" / "server.py").read_text(encoding="utf-8"))
        classes = {n.name for n in tree.body if isinstance(n, ast.ClassDef)}
        funcs = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
        self.assertTrue({"BearerKeyMiddleware", "LangGraphExecutor"} <= classes)
        self.assertTrue({"build_agent_card", "build_app"} <= funcs)
        public_paths = None
        for node in tree.body:
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id == "PUBLIC_PATHS":
                        public_paths = ast.literal_eval(node.value)
        self.assertEqual(public_paths, ("/.well-known/", "/healthz"))

    def test_graph_ast_defines_tools_and_builder(self) -> None:
        tree = ast.parse((ROOT / "agent" / "graph.py").read_text(encoding="utf-8"))
        funcs = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
        self.assertTrue({"get_reference_rates", "convert_amount", "build_model", "build_graph"} <= funcs)

    def test_bicep_template_enforces_entra_auth_and_remote_a2a(self) -> None:
        bicep = (ROOT / "infra" / "main.bicep").read_text(encoding="utf-8")
        for snippet in (
            "disableLocalAuth: true",
            "category: 'RemoteA2A'",
            "authType: 'CustomKeys'",
            "targetPort: 8080",
            "7f951dda-4ed3-4680-a7ca-43fe172d538d",
            "5e0bd9bd-7b93-4f28-af87-19fc36ad61bd",
            "53ca6127-db72-4b80-b1b0-d745d6d5456d",
        ):
            self.assertIn(snippet, bicep)


if __name__ == "__main__":
    unittest.main()
