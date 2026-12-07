"""Offline unit tests for Agents/AOAI-Model-Migration-Benchmark.

Standard library only: no Azure calls, no network access, no third-party
packages required. Run from the project root:

    python -m unittest discover -s tests -v
"""
from __future__ import annotations

import ast
import importlib.util
import json
import re
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LFS_HEADER = "version https://git-lfs.github.com/spec/v1"


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load module from {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_pure_functions_from_ast(path: Path, names: set[str], extra_globals: dict | None = None) -> dict:
    """Compile selected top-level assignments and functions without importing third-party libraries."""
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(path))
    selected = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in names:
            selected.append(node)
        elif isinstance(node, ast.Assign):
            targets = {t.id for t in node.targets if isinstance(t, ast.Name)}
            if targets & names:
                selected.append(node)
    mod_ast = ast.Module(body=selected, type_ignores=[])
    ast.fix_missing_locations(mod_ast)
    ns: dict = {"json": json, "re": re}
    if extra_globals:
        ns.update(extra_globals)
    exec(compile(mod_ast, str(path), "exec"), ns)
    return ns


def parse_json_or_lfs(path: Path) -> tuple[str, object]:
    """Return ('lfs', metadata) for a valid Git LFS pointer or ('json', parsed) for real JSON."""
    raw = path.read_text(encoding="utf-8")
    if raw.startswith(LFS_HEADER):
        meta = {}
        for line in raw.splitlines()[1:]:
            if not line.strip():
                continue
            key, _, val = line.partition(" ")
            meta[key.strip()] = val.strip()
        return "lfs", meta
    return "json", json.loads(raw)


class TestProjectStructureAndChapters(unittest.TestCase):
    def test_root_docs_and_images_exist(self):
        required = [
            "README.md",
            "README-CN.md",
            "requirements.txt",
            "apim-policy-ptu-routing.xml",
            "data/README.md",
            "docs/RESULTS.md",
            "docs/RESULTS_CN.md",
            "docs/TESTING.md",
            "docs/TESTING_CN.md",
            "images/ttft_by_scenario.png",
            "images/latency_decomposition.png",
            "images/webiq_s1_s4_s5.png",
            "images/cached_vs_uncached.png",
            "images/azure_monitor_full_dashboard.png",
            "images/live_metrics_dashboard.png",
        ]
        for rel in required:
            p = ROOT / rel
            self.assertTrue(p.is_file(), f"Missing required file: {rel}")
            self.assertGreater(p.stat().st_size, 0, f"Empty file: {rel}")

    def test_merged_chapter_subfolders_intact(self):
        priority_files = [
            "AOAI-Priority-Processing-Benchmark/README.md",
            "AOAI-Priority-Processing-Benchmark/README-CN.md",
            "AOAI-Priority-Processing-Benchmark/requirements.txt",
            "AOAI-Priority-Processing-Benchmark/scripts/benchmark_priority_processing.py",
            "AOAI-Priority-Processing-Benchmark/images/priority_processing_benchmark.png",
            "AOAI-Priority-Processing-Benchmark/data/benchmark_priority_full_v3.json",
            "AOAI-Priority-Processing-Benchmark/data/benchmark_priority_multilength.json",
        ]
        migration_files = [
            "gpt4o-to-gpt51-migration/README.md",
            "gpt4o-to-gpt51-migration/benchmark_results.json",
        ]
        for rel in priority_files + migration_files:
            p = ROOT / rel
            self.assertTrue(p.is_file(), f"Missing chapter file: {rel}")
            self.assertGreater(p.stat().st_size, 0, f"Empty chapter file: {rel}")

    def test_ptu_monitoring_and_server_assets_intact(self):
        expected = [
            "ptu-monitoring/README.md",
            "ptu-monitoring/apim-policy-ptu-routing.xml",
            "ptu-monitoring/deploy.sh",
            "ptu-monitoring/kql-queries.kql",
            "ptu-monitoring/infra/ptu-monitoring.bicep",
            "ptu-monitor-server/package.json",
            "ptu-monitor-server/src/index.js",
            "ptu-monitor-server/src/telemetry.js",
        ]
        for rel in expected:
            self.assertTrue((ROOT / rel).is_file(), f"Missing PTU asset: {rel}")

    def test_root_and_subdir_apim_policy_xml_are_identical(self):
        root_xml = (ROOT / "apim-policy-ptu-routing.xml").read_bytes()
        sub_xml = (ROOT / "ptu-monitoring/apim-policy-ptu-routing.xml").read_bytes()
        self.assertEqual(root_xml, sub_xml)


class TestPythonScriptsSyntaxAndFunctions(unittest.TestCase):
    def test_all_python_scripts_parse_with_ast(self):
        py_files = sorted(
            p for p in ROOT.rglob("*.py")
            if not p.is_relative_to(ROOT / "tests")
        )
        self.assertGreaterEqual(len(py_files), 11, "Expected 10 root scripts + 1 chapter script")
        for path in py_files:
            source = path.read_text(encoding="utf-8")
            try:
                ast.parse(source, filename=str(path))
            except SyntaxError as exc:
                self.fail(f"SyntaxError in {path.relative_to(ROOT)}: {exc}")

    def test_guardrails_script_exports_expected_models_and_queries(self):
        source = (ROOT / "scripts/benchmark_websearch_guardrails.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        funcs = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
        self.assertTrue({"parse_args", "run_s1", "run_s4", "run_s5", "main"} <= funcs)
        ns = load_pure_functions_from_ast(
            ROOT / "scripts/benchmark_websearch_guardrails.py",
            {"MODELS", "QUERIES", "GUARDRAILS"},
        )
        model_names = [row[0] for row in ns["MODELS"]]
        self.assertEqual(
            model_names,
            ["gpt-4o-mini", "gpt-5-mini", "gpt-5-nano", "gpt-5.4-mini", "gpt-5.4-nano"],
        )
        query_names = [row[0] for row in ns["QUERIES"]]
        self.assertEqual(query_names, ["pricing", "news", "weather"])
        self.assertIn("Section 12:", ns["GUARDRAILS"])

    def test_luna_sanity_checkers_via_ast_isolation(self):
        ns = load_pure_functions_from_ast(
            ROOT / "scripts/benchmark_luna_knowledge_qa.py",
            {
                "SEVEN_WONDERS_TERMS",
                "check_seven_wonders",
                "check_tcp_udp",
                "check_palindrome",
                "check_speed",
                "check_json_capitals",
            },
        )
        self.assertTrue(ns["check_seven_wonders"]("Great Wall, Petra, Colosseum, Machu Picchu, Taj Mahal"))
        self.assertFalse(ns["check_seven_wonders"]("Great Wall and Petra"))
        self.assertTrue(ns["check_tcp_udp"]("TCP is connection-oriented whereas UDP is connectionless."))
        self.assertFalse(ns["check_tcp_udp"]("HTTP runs over sockets."))
        self.assertTrue(ns["check_palindrome"]("def is_palindrome(s):\n    return True"))
        self.assertFalse(ns["check_palindrome"]("def pal(s): return True"))
        self.assertTrue(ns["check_speed"]("Average speed is 90 km/h (55.9 mph)."))
        self.assertFalse(ns["check_speed"]("Average speed is 75 km/h."))
        self.assertTrue(ns["check_json_capitals"]('{"France": {"capital": "Paris", "population_millions": 68}}'))
        self.assertFalse(ns["check_json_capitals"]("not json"))

    def test_verify_luna_readme_numbers_math_and_filtering(self):
        mod = load_module(ROOT / "scripts/verify_luna_readme_numbers.py", "verify_luna_readme_numbers")
        self.assertAlmostEqual(mod.pct([1.0, 2.0, 3.0, 4.0], 0.5), 2.5)
        self.assertAlmostEqual(mod.pct([10.0, 20.0, 30.0, 40.0], 0.95), 38.5)
        self.assertEqual(len(mod.CUSTOMER_SCREENSHOT), 25)
        self.assertAlmostEqual(max(mod.CUSTOMER_SCREENSHOT), 61.918)
        self.assertEqual(sum(v > 5 for v in mod.CUSTOMER_SCREENSHOT), 10)
        self.assertGreater(mod.permutation_p([1.0, 2.0, 3.0], [1.0, 2.0, 3.0], iters=500), 0.5)
        self.assertLess(mod.permutation_p([1.0, 1.1, 1.2, 1.3], [9.0, 9.1, 9.2, 9.3], iters=500), 0.05)

        sample = {
            "records": [
                {"model": "gpt-5.6-luna", "reasoning_effort": "none", "stream": True, "query": "seven_wonders",
                 "warmup": True, "success": True, "auth_seconds": 0.0, "e2e": 9.9, "ttft": 4.0,
                 "visible_tps": 100.0, "output_tokens": 200, "reasoning_tokens": 0, "cached_tokens": 0, "input_tokens": 15},
                {"model": "gpt-5.6-luna", "reasoning_effort": "none", "stream": True, "query": "seven_wonders",
                 "warmup": False, "success": True, "auth_seconds": 6.34, "e2e": 11.42, "ttft": 7.86,
                 "visible_tps": 80.0, "output_tokens": 200, "reasoning_tokens": 0, "cached_tokens": 0, "input_tokens": 15},
                {"model": "gpt-5.6-luna", "reasoning_effort": "none", "stream": True, "query": "seven_wonders",
                 "warmup": False, "success": False, "auth_seconds": 0.0, "e2e": 5.0, "ttft": None,
                 "visible_tps": None, "output_tokens": 0, "reasoning_tokens": 0, "cached_tokens": 0, "input_tokens": 15},
                {"model": "gpt-5.6-luna", "reasoning_effort": "none", "stream": True, "query": "seven_wonders",
                 "warmup": False, "success": True, "auth_seconds": 0.0, "e2e": 2.0, "ttft": 0.9,
                 "visible_tps": 160.0, "output_tokens": 220, "reasoning_tokens": 0, "cached_tokens": 1199, "input_tokens": 1202},
                {"model": "gpt-5.6-luna", "reasoning_effort": "none", "stream": True, "query": "seven_wonders",
                 "warmup": False, "success": True, "auth_seconds": 0.0, "e2e": 2.4, "ttft": 1.1,
                 "visible_tps": 170.0, "output_tokens": 230, "reasoning_tokens": 0, "cached_tokens": 1199, "input_tokens": 1202},
            ]
        }
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "benchmark_luna_knowledge_qa_test.json"
            p.write_text(json.dumps(sample), encoding="utf-8")
            rows = mod.cells(p)
        self.assertEqual(len(rows), 1)
        row = rows[0]
        # Warmup dropped; 4 non-warmup rows, only 2 valid (1 failed, 1 auth_seconds > 0.5 excluded)
        self.assertEqual(row["n"], 4)
        self.assertEqual(row["n_ok"], 2)
        self.assertAlmostEqual(row["nums"]["ttft_p50"], 1.0)
        self.assertAlmostEqual(row["nums"]["e2e_p50"], 2.2)
        self.assertEqual(row["ints"]["cache_hits"], 2)


class TestApimPolicyAndMonitoringAssets(unittest.TestCase):
    def test_apim_policy_xml_structure_and_routing_rules(self):
        xml_path = ROOT / "apim-policy-ptu-routing.xml"
        tree = ET.parse(xml_path)
        root = tree.getroot()
        self.assertEqual(root.tag, "policies")
        sections = {child.tag: child for child in root}
        self.assertEqual(set(sections.keys()), {"inbound", "backend", "outbound", "on-error"})

        # Inbound proactive routing
        cache_lookup = sections["inbound"].find("cache-lookup-value")
        self.assertIsNotNone(cache_lookup)
        self.assertEqual(cache_lookup.attrib.get("key"), "ptu-utilization")
        backends = [el.attrib.get("backend-id") for el in sections["inbound"].iter("set-backend-service")]
        self.assertEqual(backends, ["paygo-backend", "ptu-backend"])
        inbound_text = ET.tostring(sections["inbound"], encoding="unicode")
        self.assertIn("{{ptu-routing-threshold}}", inbound_text)

        # Backend 429 retry + non-buffered SSE streaming
        retry = sections["backend"].find("retry")
        self.assertIsNotNone(retry)
        self.assertIn("429", retry.attrib.get("condition", ""))
        self.assertEqual(retry.attrib.get("count"), "1")
        fwd = retry.find("forward-request")
        self.assertIsNotNone(fwd)
        self.assertEqual(fwd.attrib.get("buffer-response"), "false")
        self.assertEqual(fwd.attrib.get("buffer-request-body"), "true")

        # Outbound header extraction, 60s cache, custom metric emission
        outbound_text = ET.tostring(sections["outbound"], encoding="unicode")
        self.assertIn("x-ratelimit-remaining-tokens", outbound_text)
        self.assertIn("x-ratelimit-limit-tokens", outbound_text)
        cache_stores = list(sections["outbound"].iter("cache-store-value"))
        self.assertGreaterEqual(len(cache_stores), 2)
        for store in cache_stores:
            self.assertEqual(store.attrib.get("key"), "ptu-utilization")
            self.assertEqual(store.attrib.get("duration"), "60")
        metric = next(sections["outbound"].iter("emit-metric"), None)
        self.assertIsNotNone(metric)
        self.assertEqual(metric.attrib.get("name"), "PTU Utilization")
        self.assertEqual(metric.attrib.get("namespace"), "AOAI-PTU")

    def test_kql_queries_and_bicep_thresholds(self):
        kql = (ROOT / "ptu-monitoring/kql-queries.kql").read_text(encoding="utf-8")
        for idx in range(1, 8):
            self.assertRegex(kql, rf"--\s*{idx}\.", f"Missing KQL query #{idx}")
        self.assertIn("ProvisionedManagedUtilizationV2", kql)
        self.assertIn("AzureDiagnostics", kql)

        bicep = (ROOT / "ptu-monitoring/infra/ptu-monitoring.bicep").read_text(encoding="utf-8")
        self.assertIn("param alertWarningThreshold int = 80", bicep)
        self.assertIn("param alertCriticalThreshold int = 95", bicep)
        self.assertIn("param apimRoutingThreshold int = 95", bicep)
        self.assertIn("Microsoft.Insights/diagnosticSettings", bicep)
        self.assertIn("Microsoft.Insights/metricAlerts", bicep)


class TestDataFilesAndGitLfsHandling(unittest.TestCase):
    def test_data_readme_documents_expected_output_patterns(self):
        text = (ROOT / "data/README.md").read_text(encoding="utf-8")
        for pattern in [
            "benchmark_websearch_guardrails_*.json",
            "benchmark_webiq_personal_search_search_*.json",
            "benchmark_webiq_personal_search_e2e_*.json",
            "benchmark_luna_knowledge_qa_*.json",
        ]:
            self.assertIn(pattern, text)

    def test_chapter_and_server_json_files_are_valid_json_or_valid_lfs_pointers(self):
        json_paths = [
            "AOAI-Priority-Processing-Benchmark/data/benchmark_priority_full_v3.json",
            "AOAI-Priority-Processing-Benchmark/data/benchmark_priority_multilength.json",
            "gpt4o-to-gpt51-migration/benchmark_results.json",
            "ptu-monitor-server/package.json",
            "ptu-monitor-server/package-lock.json",
        ]
        for rel in json_paths:
            kind, payload = parse_json_or_lfs(ROOT / rel)
            if kind == "lfs":
                self.assertIn("oid", payload, f"LFS pointer missing oid in {rel}")
                self.assertRegex(payload["oid"], r"^sha256:[0-9a-f]{64}$", f"Invalid LFS sha256 in {rel}")
                self.assertIn("size", payload, f"LFS pointer missing size in {rel}")
                self.assertGreater(int(payload["size"]), 0, f"Non-positive LFS size in {rel}")
            else:
                self.assertTrue(bool(payload), f"Empty JSON object in {rel}")


class TestEvidenceNumberParity(unittest.TestCase):
    def test_tco_and_tpm_utilization_arithmetic(self):
        # 100M cached input + 20M output tokens per month (docs/RESULTS.md Section 4.2)
        self.assertEqual(round(100 * 75 + 20 * 600), 19500)   # gpt-4o-mini
        self.assertEqual(round(100 * 20 + 20 * 1250), 27000)  # gpt-5.4-nano
        self.assertEqual(round(100 * 80 + 20 * 4500), 98000)  # gpt-5.4-mini
        # TPM utilization on 950K TPM limit (docs/RESULTS.md Section 7.7)
        self.assertAlmostEqual(round(64425 / 950000 * 100, 2), 6.78)
        self.assertAlmostEqual(round(12885 / 950000 * 100, 2), 1.36)

    def test_readme_headline_numbers_match_moved_results_and_chapters(self):
        en = (ROOT / "README.md").read_text(encoding="utf-8")
        cn = (ROOT / "README-CN.md").read_text(encoding="utf-8")
        results_en = (ROOT / "docs/RESULTS.md").read_text(encoding="utf-8")
        priority_en = (ROOT / "AOAI-Priority-Processing-Benchmark/README.md").read_text(encoding="utf-8")
        earlier_en = (ROOT / "gpt4o-to-gpt51-migration/README.md").read_text(encoding="utf-8")

        root_numbers = [
            "0.57", "0.59", "1.57", "1.90", "2.08", "1.85", "1.99",
            "19,500", "27,000", "98,000", "2,533", "4,912",
            "183", "194", "0.84", "0.99", "1.10", "1.75", "2.45",
            "175", "3.89", "2.04", "0.92", "62.16", "29.48", "0.808", "0.908", "2.354", "3.741",
            "300", "64,425", "6.78", "5.7",
        ]
        for token in root_numbers:
            self.assertIn(token, results_en, f"{token} missing from docs/RESULTS.md")
            self.assertIn(token, en, f"{token} missing from README.md")
            self.assertIn(token, cn, f"{token} missing from README-CN.md")

        priority_numbers = ["216", "1296", "1221", "38.2", "63.6", "14.4", "9.1", "3296", "1590"]
        for token in priority_numbers:
            self.assertIn(token, priority_en, f"{token} missing from AOAI-Priority-Processing-Benchmark/README.md")
            self.assertIn(token, en, f"{token} missing from README.md")
            self.assertIn(token, cn, f"{token} missing from README-CN.md")

        earlier_numbers = ["35", "1.45", "1.72", "0.54", "0.97", "95.9", "74.3", "0.0603", "0.0258", "2.01", "2.67"]
        for token in earlier_numbers:
            self.assertIn(token, earlier_en, f"{token} missing from gpt4o-to-gpt51-migration/README.md")
            self.assertIn(token, en, f"{token} missing from README.md")
            self.assertIn(token, cn, f"{token} missing from README-CN.md")


if __name__ == "__main__":
    unittest.main()
