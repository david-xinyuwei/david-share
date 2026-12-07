import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODING = ROOT / "coding-matrix"
EV = ROOT / "evidence/coding-matrix-20261026"
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.append(str(CODING))
import coding_data  # noqa: E402
import judge  # noqa: E402
import render_coding  # noqa: E402


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


coding_analyze = load("coding_analyze", CODING / "analyze.py")
prepare = load("coding_prepare", CODING / "prepare.py")
gateway_analyze = load("gateway_cache_analyze", ROOT / "gateway-cache/analyze_cache_matrix.py")
gateway_score = load("gateway_score", ROOT / "gateway-cache/swebench_score.py")
gateway_prepare = load("gateway_prepare", ROOT / "gateway-cache/build_swebench_problems.py")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def run(*args):
    return subprocess.run([sys.executable, "-B", *map(str, args)], capture_output=True, text=True,
                          encoding="utf-8", timeout=300)


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = coding_data.load()

    def test_facts_recompute_from_the_records(self):
        for script, run_dir in (("analyze.py", "matrix"), ("cache_analyze.py", "cache")):
            result = run(CODING / script, "--run-dir", EV / run_dir, "--check")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(json.loads(result.stdout)["status"], "PASS")

    def test_tampered_record_fails_the_check(self):
        with tempfile.TemporaryDirectory() as temporary:
            copy = Path(temporary) / "matrix"
            shutil.copytree(EV / "matrix", copy)
            judged = copy / "judged.jsonl"
            rows = judged.read_text(encoding="utf-8").splitlines()
            first = json.loads(rows[0])
            first["passed"] = not first["passed"]
            judged.write_text("\n".join([json.dumps(first)] + rows[1:]) + "\n", encoding="utf-8")
            result = run(CODING / "analyze.py", "--run-dir", copy, "--check")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("differs", result.stderr)

    def test_export_manifest_and_redactions(self):
        manifest = json.loads((EV / "_export_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(len(manifest["files"]), 30)
        for item in manifest["files"]:
            data = (EV / item["file"]).read_bytes()
            self.assertEqual(sha(data), item["sha256"], item["file"])
            self.assertEqual(item["identical_to_source"], item["file"] not in manifest["replaced"], item["file"])
        self.assertEqual(set(manifest["replaced"]), {"smoke/run.json", "pilot-32k/run.json", "pilot-32k/environment.txt",
                                                     "matrix/run.json", "matrix/environment.txt"})

    def test_public_scripts_match_provenance(self):
        provenance = json.loads((EV / "provenance.json").read_text(encoding="utf-8"))
        files = {p.relative_to(CODING).as_posix() for p in CODING.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
        self.assertEqual(files, set(provenance["publicFiles"]))
        for name, item in provenance["publicFiles"].items():
            self.assertEqual(sha((CODING / name).read_bytes()), item["sha256"], name)
        for name in ("bench.py", "probe.py", "cache_test.py", "judge/Dockerfile", "judge/npm-test.sh", "judge/cpp-test.sh"):
            self.assertTrue(provenance["publicFiles"][name]["identical_to_measured"], name)
        for name, item in provenance["publicFiles"].items():
            if item["identical_to_measured"] is False:
                self.assertTrue(item["change"], name)

    def test_readme_step4_record_matches_the_published_client(self):
        record = json.loads((EV / "readme-step4.json").read_text(encoding="utf-8"))
        self.assertEqual((record["exit_code"], record["stderr_result"]["status"], record["stderr_result"]["http_status"]),
                         (0, "completed", 200))
        self.assertEqual(set(record["public_file_sha256"]), {"claude_api.py", "pricing.py", "call_once.py"})
        for name, digest in record["public_file_sha256"].items():
            self.assertEqual(sha((CODING / name).read_bytes()), digest, f"{name} changed after README step 4 was run")

    def test_problem_list_matches_the_measured_prompts(self):
        listed = json.loads((ROOT / "data/coding-problems.json").read_text(encoding="utf-8"))
        problems = self.d["problems"]
        self.assertEqual(len(listed["problems"]), 18)
        self.assertEqual(listed["system_prompt_sha256"], sha(problems["system_prompt"].encode("utf-8")))
        self.assertEqual(listed["system_prompt_sha256"], sha(prepare.SYSTEM_PROMPT.encode("utf-8")))
        for entry, problem in zip(listed["problems"], problems["problems"]):
            self.assertEqual(entry["id"], problem["id"])
            self.assertEqual(entry["user_message_sha256"], sha(problem["user_message"].encode("utf-8")))
        self.assertEqual({p.split("/")[0] for p in (e["id"] for e in listed["problems"])},
                         {"cpp", "go", "java", "javascript", "python", "rust"})

    def test_counts(self):
        m = coding_data.matrix_numbers(self.d)
        self.assertEqual((m["requests"], m["measured"], m["warmups"], m["completed"]), (1155, 1134, 21, 1130))
        self.assertEqual(len(self.d["cells"]), 21)
        self.assertTrue(all(c["attempted"] == 54 for c in self.d["cells"].values()))
        self.assertEqual(self.d["runs"]["probe"]["requests"], 102)
        self.assertEqual(self.d["runs"]["cache"]["requests"], 264)
        self.assertEqual(m["http"], {200: 1155})

    def test_historical_grids_match_the_facts(self):
        for name in ("README.md", "README_CN.md", "docs/results.md", "docs/results_CN.md"):
            text = (ROOT / name).read_text(encoding="utf-8")
            for model, mode in coding_data.ROWS:
                rows = re.findall(rf"^\| {re.escape(coding_data.NAME[model])} · `{mode}` \| (.+) \|$", text, re.MULTILINE)
                self.assertEqual(len(rows), 3, (name, model, mode))
                passes, first_text, cost = [row.split(" | ") for row in rows]
                for index, effort in enumerate(coding_data.EFFORTS):
                    cell = coding_data.cell(self.d, model, mode, effort)
                    if cell is None:
                        self.assertNotRegex(passes[index], r"\d")
                        continue
                    self.assertEqual(passes[index], f"{cell['passed']}/{cell['attempted']}")
                    self.assertEqual(first_text[index], render_coding.secs(cell["first_text_p50_s"]))
                    self.assertEqual(cost[index], render_coding.usd(cell["cost_per_1k_requests_usd"]))

    def test_support_table_covers_all_modes_and_omitted_effort(self):
        rows = render_coding.support_matrix_rows(self.d)
        self.assertEqual(len(rows), 12)
        self.assertEqual(sum(status == 200 for row in rows for status in row["efforts"].values()), 26)
        self.assertEqual(sum(row["cache_observed"] for row in rows), 5)
        for row in rows:
            self.assertEqual(tuple(row["efforts"]), (*coding_data.EFFORTS, "omitted"))
            if row["mode"] == "enabled":
                self.assertEqual(set(row["efforts"].values()), {400})

    def test_cache_table_values_use_each_model_and_scenario(self):
        values = render_coding.cache_setting_values(self.d)
        turns = coding_data.cache_numbers(self.d)["turns"]
        for model in coding_data.MODELS:
            deployment = coding_data.DEPLOYMENT[model]
            for scenario in ("auto", "system_only", "system_plus_auto"):
                shares = [turns[(deployment, scenario, turn)]["read_share"] for turn in (2, 3, 4)]
                self.assertEqual(values[model][scenario]["min"], min(shares))
                self.assertEqual(values[model][scenario]["max"], max(shares))
                self.assertEqual(values[model][scenario]["new_conversation"],
                                 turns[(deployment, scenario + "_second", 1)]["read_share"])
            self.assertEqual(values[model]["idle_5m"], 0)
            self.assertGreater(values[model]["idle_1h"], 0)

    def test_complete_table_figures_preserve_cells_and_scope(self):
        for chinese in (False, True):
            first = ET.fromstring(render_coding.support_figure(self.d, chinese))
            second = ET.fromstring(render_coding.cache_settings_figure(self.d, chinese))
            self.assertEqual(len(first.findall('.//*[@data-unsupported="true"]')), 46)
            self.assertEqual(len({node.get("data-row") for node in first.findall('.//*[@data-row]')}), 12)
            cache_cells = first.findall('.//*[@data-column="8"]')
            self.assertEqual(len(cache_cells), 12)
            self.assertTrue(all(node.get("data-unsupported") == "false" for node in cache_cells))
            self.assertEqual({"".join(node.itertext()).strip() for node in cache_cells},
                             {"适用", "不适用"} if chinese else {"Applicable", "Not applicable"})
            self.assertFalse(first.findall('.//{http://www.w3.org/2000/svg}line'))
            for node in first.findall('.//*[@data-unsupported="true"]'):
                self.assertEqual(" ".join("".join(node.itertext()).split()),
                                 "不支持" if chinese else "Not supported")
            self.assertEqual(len({node.get("data-row") for node in second.findall('.//*[@data-row]')}), 7)
            self.assertEqual(len(second.findall('.//*[@data-row]')), 42)
            language = "zh" if chinese else "en"
            markup = render_coding.support_tables(self.d, chinese, language)
            self.assertIn(f"images/parameter-support-{language}.svg", markup)
            self.assertIn(f"images/cache-settings-{language}.svg", markup)
            self.assertIn("26", markup)
            self.assertIn("ACA", markup)
            self.assertIn("probe/probe_results.jsonl", markup)
            self.assertIn("cache/cache_results.jsonl", markup)

    def test_homepage_keeps_reference_parameter_figures_and_latest_status(self):
        for chinese, language in ((False, "en"), (True, "zh")):
            markup = render_coding.purpose(self.d, chinese, language)
            self.assertIn(f"images/parameter-support-{language}.svg", markup)
            self.assertIn(f"images/cache-settings-{language}.svg", markup)
            self.assertIn("output_config.effort", markup)
            self.assertIn("650/650", markup)
            self.assertIn("624", markup)
            self.assertNotIn("154/650", markup)
            self.assertLess(markup.index("images/parameter-support-"), markup.index("images/cache-settings-"))

    def test_homepage_states_what_the_repository_does_not_establish(self):
        for chinese, language in ((False, "en"), (True, "zh")):
            markup = render_coding.purpose(self.d, chinese, language)
            self.assertIn("不证明生产容量、配额上限或任何历史故障已解决" if chinese else
                          "does not establish production capacity, quota limits or the resolution of any earlier incident", markup)

    def test_current_run_environment_is_stated_beside_the_results(self):
        env = json.loads((ROOT / "evidence/gateway-cache-20261026/environment.json").read_text(encoding="utf-8"))
        self.assertEqual(env["run_updated_utc"], gateway_analyze.analyze(ROOT / "evidence/gateway-cache-20261026")["run_updated_utc"])
        for chinese in (False, True):
            for detailed in (False, True):
                markup = render_coding.gateway_snapshot(chinese, detailed=detailed)
                self.assertIn("2026-10-26 至 10-27 批次的运行环境" if chinese else "Environment of the 2026-10-26–27 run", markup)
                os_text = env["client"]["os"].replace("Ubuntu 24.04, kernel ", "Ubuntu 24.04，内核 ") if chinese else env["client"]["os"]
                for value in ("Standard_D4s_v5", os_text, env["client"]["python"], env["client"]["httpx"],
                              "LiteLLM 1.106.2", env["gateway"]["image_digest"][:19], env["run"]["started_utc"],
                              env["run"]["completed_utc"], "evidence/gateway-cache-20261026/environment.json"):
                    self.assertIn(value, markup, value)
                self.assertLess(markup.index("Environment of the 2026-10-26–27 run" if not chinese else "2026-10-26 至 10-27 批次的运行环境"),
                                markup.index("TTFT P50 / P95"))
                environment_tables = [line for line in markup.splitlines() if line.startswith("| ") and "Standard_D4s_v5" in line]
                self.assertEqual(len(environment_tables), 1 if detailed else 0)

    def test_results_end_with_the_repository_layout_and_notices(self):
        tracked = {"README.md", "README_CN.md", "docs/", "gateway-cache/", "coding-matrix/", "deploy/", "data/",
                   "evidence/", "images/", "scripts/", "tests/", "NOTICE.md"}
        for chinese in (False, True):
            markup = render_coding.directories(chinese)
            listed = set(re.findall(r"`([^`]+)`", markup))
            self.assertEqual(listed & tracked, tracked)
            self.assertIn("[`NOTICE.md`](NOTICE.md)", markup)
            for path in tracked:
                self.assertTrue((ROOT / path).exists(), path)
        for filename in ("README.md", "README_CN.md"):
            text = (ROOT / filename).read_text(encoding="utf-8")
            self.assertIn("[`NOTICE.md`](NOTICE.md)", text)
            self.assertLess(text.index("Where they come from:" if filename == "README.md" else "数据来源："), text.index("NOTICE.md"))

    def test_testing_page_states_the_windows_long_path_prerequisite(self):
        for chinese in (False, True):
            markup = render_coding.testing_offline(chinese)
            self.assertIn("core.longpaths=true", markup)
            self.assertLess(markup.index("core.longpaths"), markup.index("```bash"))

    def test_retired_direct_method_is_not_current_or_default(self):
        for chinese, language in ((False, "en"), (True, "zh")):
            markup = render_coding.purpose(self.d, chinese, language)
            self.assertNotIn("1. **Direct from a VM", markup)
            self.assertNotIn("1. **从 VM 直连", markup)
            self.assertNotIn("Results come from this method unless", markup)
            self.assertNotIn("除非某节另有说明，结果都来自这种方法", markup)
            self.assertNotIn("In method 1", markup)
            self.assertNotIn("方法 1 的所有请求", markup)
            self.assertIn("当前测试方法" if chinese else "Current test method", markup)
            self.assertNotIn("**已取缔的方案，仅保留历史证据。**" if chinese else "**Retired method, historical evidence only.**", markup)
            self.assertIn("通过请求顶层 `cache_control` 开启提示缓存" if chinese else "Prompt caching is enabled with top-level `cache_control`", markup)
            steps = render_coding.steps(self.d, chinese)
            self.assertIn("gateway-cache/aca_cache_matrix.py", steps)
            self.assertIn("--gateway-url", steps)
            self.assertIn("--manifest data/gateway-cache-problems.json", steps)
            self.assertIn("--run-dir \"$RUN\"", steps)
            self.assertNotIn("call_once.py", steps)
            self.assertNotIn("az vm create", steps)
            historical = render_coding.steps(self.d, chinese, historical=True)
            self.assertIn("仅供历史参考" if chinese else "reference only", historical)
            self.assertIn("call_once.py", historical)

    def test_topology_shows_current_gateway_path_not_old_results(self):
        for chinese in (False, True):
            root = ET.fromstring(render_coding.topology(self.d, chinese))
            text = " ".join(root.itertext())
            self.assertEqual(len(root.findall('.//{http://www.w3.org/2000/svg}image')), 3)
            for value in ("Linux VM", "ACA / LiteLLM", "Microsoft Foundry", "East US 2", "cache_control",
                          "1h", "26", "12", "624", "650"):
                self.assertIn(value, text)
            self.assertNotIn("1,134", text)
            self.assertNotIn("Docker", text)
            self.assertIn("历史" if chinese else "Historical", text)
            self.assertIn("计划" if chinese else "Plan:", text)
            for model in ("Opus 5.5", "Sonnet 5.5", "Haiku 5.5"):
                self.assertIn(f"{model} · Global PAYGO", text)
            self.assertEqual(len(root.findall('.//*[@data-model-bullet="true"]')), 3)

    def test_thinking_comparison_uses_matched_efforts(self):
        for model in ("sonnet", "haiku"):
            item = self.d["facts"]["intervals"]["thinking"][model]
            self.assertEqual([c.split("|")[2] for c in item["on_cells"]], ["low", "medium", "high"])
            self.assertEqual([c.split("|")[2] for c in item["off_cells"]], ["low", "medium", "high"])
            low, high = item["difference_ci95"]
            self.assertLessEqual(low, item["difference"])
            self.assertLessEqual(item["difference"], high)
            self.assertEqual(item["problems_better_on"] + item["problems_better_off"] + item["problems_equal"], 18)


class GatewayCacheAnalysisTests(unittest.TestCase):
    def test_frozen_problem_manifest_rejects_source_order_and_hash_drift(self):
        manifest = json.loads((ROOT / "data/gateway-cache-problems.json").read_text(encoding="utf-8"))
        gateway_prepare.verify_manifest(manifest, manifest)
        for field in ("revision", "parquet_sha256"):
            changed = json.loads(json.dumps(manifest))
            changed["source"][field] = "changed"
            with self.assertRaisesRegex(ValueError, "frozen manifest"):
                gateway_prepare.verify_manifest(changed, manifest)
        changed = json.loads(json.dumps(manifest))
        changed["problems"].reverse()
        with self.assertRaisesRegex(ValueError, "order or prompt hashes"):
            gateway_prepare.verify_manifest(changed, manifest)
        changed = json.loads(json.dumps(manifest))
        changed["problems"][0]["user_message_sha256"] = "changed"
        with self.assertRaisesRegex(ValueError, "order or prompt hashes"):
            gateway_prepare.verify_manifest(changed, manifest)

    def test_output_rate_uses_per_request_totals_and_reports_missing_values(self):
        rows = [{"model": "claude-sonnet-5-5", "cost_usd": 0.01,
                 "usage": {"output_tokens": tokens, "output_tokens_details": {"thinking_tokens": tokens // 2}},
                 "timing": {"first_text": 1, "end": duration}}
                for tokens, duration in ((120, 2), (200, 10), (30, 3))]
        summary = gateway_analyze.side(rows)
        self.assertEqual(summary["output_tokens_per_second_p50"], 20)
        self.assertEqual(summary["output_rate_samples"], 3)
        rows[0]["usage"].pop("output_tokens")
        rows[1]["timing"]["end"] = 0
        summary = gateway_analyze.side(rows)
        self.assertEqual(summary["output_tokens_per_second_p50"], 10)
        self.assertEqual(summary["output_rate_samples"], 1)
        rows[2]["timing"].pop("end")
        self.assertIsNone(gateway_analyze.side(rows)["output_tokens_per_second_p50"])

    def test_official_grading_matches_captured_answers(self):
        result = gateway_score.check_public(ROOT / "evidence/gateway-score-20261027",
                                            ROOT / "evidence/gateway-cache-20261026")
        self.assertEqual((result["denominator"], result["resolved"], result["batches"]), (624, 245, 52))
        self.assertEqual(result["gold_controls"], 12)
        self.assertEqual(len(result["official_ambiguous_flags"]), 6)
        self.assertEqual(sum(result["outcomes"].values()), 624)

    def test_published_snapshot_recomputes_and_covers_all_cells(self):
        directory = ROOT / "evidence/gateway-cache-20261026"
        facts = gateway_analyze.analyze(directory)
        self.assertEqual(facts, json.loads((directory / "interim-facts.json").read_text(encoding="utf-8")))
        self.assertEqual(len(facts["by_cell"]), 26)
        self.assertEqual(facts["coverage"]["observed_requests"] + facts["coverage"]["missing_from_snapshot"], 650)
        self.assertTrue(facts["coverage"]["collection_complete"])
        self.assertEqual(facts["cache_hit_pairs"], 302)
        self.assertEqual(len(facts["excluded_cache_pairs"]), 2)
        self.assertEqual([facts["by_model"][model]["completed_pairs"] for model in gateway_analyze.MODELS],
                         [71, 117, 116])
        manifest = json.loads((directory / "_export_manifest.json").read_text(encoding="utf-8"))
        for item in manifest["files"]:
            self.assertEqual(sha((directory / item["file"]).read_bytes()), item["sha256"])
        for chinese in (False, True):
            markup = render_coding.gateway_snapshot(chinese, detailed=True)
            self.assertIn("650", markup)
            self.assertIn("624", markup)
            self.assertIn("245", markup)
            self.assertIn("COMPLETED", markup)
            self.assertIn("不等于全部通过" if chinese else "not universal success", markup)
            self.assertLess(markup.index("性能测试结果" if chinese else "performance results"),
                            markup.index("性能之后：代码正确率" if chinese else "Code correctness after performance"))
            for cell in facts["by_cell"]:
                model, mode, effort = cell.split("|")
                self.assertIn(f"| {coding_data.NAME[model]} | `{mode}` | `{effort}` |", markup)

    def test_current_performance_tables_keep_every_configuration_and_metric(self):
        facts = gateway_analyze.analyze(ROOT / "evidence/gateway-cache-20261026")
        score = json.loads((ROOT / "evidence/gateway-score-20261027/score-summary.json").read_text(encoding="utf-8"))
        grades = {item["cell_id"]: item for item in score["cells"]}
        for chinese in (False, True):
            for detailed in (False, True):
                markup = render_coding.gateway_snapshot(chinese, detailed=detailed)
                self.assertIn("TTFT P50 / P95", markup)
                self.assertIn("E2E P50 / P95", markup)
                self.assertIn("tokens/s", markup)
                self.assertIn("usage.output_tokens / timing.end", markup)
                self.assertIn("当前批次未保留逐请求出站审计" if chinese else
                              "Per-request outbound audit is not retained for the current batch", markup)
                headers = [line for line in markup.splitlines() if line.startswith("|") and "TTFT" in line and "tokens/s" in line]
                self.assertEqual(len(headers), 1)
                if not detailed:
                    self.assertEqual(len(re.findall(r"^\|[-:|]+\|$", markup, re.MULTILINE)), 1)
                first = "第1次" if chinese else "Request 1"
                second = "第2次" if chinese else "Request 2"
                for cell, item in facts["by_cell"].items():
                    model, mode, effort = cell.split("|")
                    label = f"| {coding_data.NAME[model]}<br>`{mode}` / `{effort}` |"
                    rows = [line for line in markup.splitlines() if line.startswith(label)]
                    self.assertEqual(len(rows), 1, cell)
                    row = rows[0]
                    self.assertEqual(row.count(first), 6)
                    self.assertEqual(row.count(second), 6)
                    for tag, state in ((first, "cold"), (second, "warm")):
                        observed = item[state]
                        self.assertIn(f"{tag}: {render_coding.secs(observed['first_text_p50'])} / {render_coding.secs(observed['first_text_p95'])}", row)
                        self.assertIn(f"{tag}: {render_coding.secs(observed['end_p50'])} / {render_coding.secs(observed['end_p95'])}", row)
                        self.assertIn(f"{tag}: {observed['output_tokens_per_second_p50']:.2f}", row)
                        self.assertIn(f"{tag}: {render_coding.usd(observed['cost_usd_per_request'], 6)}", row)
                        self.assertIn(f"{tag}: {render_coding.pct(observed['read_share'], 2)}", row)
                        self.assertIn(f"{tag}: {item['groups']}", row)
                    graded = grades[cell]
                    self.assertIn(f"| {graded['resolved']}/{graded['denominator']} ({100 * graded['resolved'] / graded['denominator']:.2f}%) |", row)

    def snapshot(self, directory):
        directory = Path(directory)
        cells = [{"cell_id": f"sonnet|adaptive|{effort}", "model": "claude-sonnet-5-5",
                  "mode": "adaptive", "effort": effort} for effort in ("low", "medium")]
        run_record = {"status": "RUNNING", "updated_utc": "2026-10-27T00:08:00Z", "cost_usd": 0.03,
                      "budget_usd": 75, "counts": {"claude-sonnet-5-5": {"completed": 2, "max_tokens": 1}},
                      "planned": {"claude-sonnet-5-5": 6},
                      "config": {"started_utc": "2026-10-27T00:00:00Z", "cells": cells,
                                 "problem_ids": ["example"], "repeats": 2, "endpoint_host": "private.invalid"}}
        rows = []
        for repeat in range(3):
            rows.append({"task_id": f"sample-{repeat}", "cell_id": cells[0]["cell_id"], "problem_id": "example",
                         "model": "claude-sonnet-5-5", "kind": "measured" if repeat else "warmup",
                         "repeat": repeat, "attempt": 1, "final": True, "sent_utc": f"2026-10-27T00:00:0{repeat}Z",
                         "status": "max_tokens" if repeat == 2 else "completed", "http_status": 200,
                         "message_id": f"message-{repeat}", "text": "private-output",
                         "headers": {"Authorization": "private-marker", "llm_provider-x-ms-region": "East US 2"},
                         "request_params": {"stream": True, "private_field": "private-marker"},
                         "usage": {"input_tokens": 1, "cache_creation_input_tokens": 100 if repeat == 1 else 0,
                                   "cache_read_input_tokens": 100 if repeat == 2 else 0, "output_tokens": 10},
                         "timing": {"first_event": 0.1, "first_text": 0.2, "end": 0.3}, "cost_usd": 0.01})
        (directory / "run.json").write_text(json.dumps(run_record), encoding="utf-8")
        (directory / "responses_sonnet.jsonl").write_text("\n".join(map(json.dumps, rows)) + "\n", encoding="utf-8")
        return directory

    def test_partial_snapshot_keeps_missing_cells_and_truncations(self):
        with tempfile.TemporaryDirectory() as temporary:
            facts = gateway_analyze.analyze(self.snapshot(temporary))
        self.assertEqual((facts["coverage"]["observed_requests"], facts["coverage"]["planned_requests"]), (3, 6))
        self.assertEqual(facts["coverage"]["missing_from_snapshot"], 3)
        self.assertFalse(facts["coverage"]["collection_complete"])
        self.assertEqual(facts["groups_complete"], 0)
        self.assertEqual(facts["by_cell"]["sonnet|adaptive|medium"]["requests"], 0)
        self.assertEqual(facts["by_cell"]["sonnet|adaptive|low"]["statuses"]["max_tokens"], 1)

    def test_duplicate_final_request_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = self.snapshot(temporary)
            response_file = directory / "responses_sonnet.jsonl"
            content = response_file.read_text(encoding="utf-8")
            response_file.write_text(content + content.splitlines()[0] + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Duplicate final task_id"):
                gateway_analyze.analyze(directory)

    def test_transport_counts_do_not_hide_a_retried_429(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = self.snapshot(temporary)
            path = directory / "responses_sonnet.jsonl"
            records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
            retry = dict(records[1], final=False, http_status=429, status="http_error", usage=None)
            records[1]["attempt"] = 2
            path.write_text("\n".join(map(json.dumps, [retry, *records])) + "\n", encoding="utf-8")
            facts = gateway_analyze.analyze(directory)
        self.assertEqual(facts["coverage"]["observed_requests"], 3)
        self.assertEqual(facts["transport"], {"attempts": 4, "http_statuses": {"429": 1, "200": 3},
                                            "retry_attempts": 1})
        self.assertEqual(facts["thinking_by_mode"]["adaptive"]["usage_requests"], 0)

    def test_completed_cache_expiry_is_not_a_warm_hit(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = self.snapshot(temporary)
            path = directory / "responses_sonnet.jsonl"
            records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
            records[-1]["status"] = "completed"
            records[-1]["usage"]["cache_read_input_tokens"] = 0
            records[-1]["usage"]["cache_creation_input_tokens"] = 100
            path.write_text("\n".join(map(json.dumps, records)) + "\n", encoding="utf-8")
            facts = gateway_analyze.analyze(directory)
            self.assertEqual(facts["groups_complete"], 1)
            self.assertEqual(facts["cache_hit_pairs"], 0)
            self.assertEqual(len(facts["excluded_cache_pairs"]), 1)
            self.assertEqual(facts["coverage"]["observed_requests"], 3)
            self.assertEqual(facts["by_cell"]["sonnet|adaptive|low"]["completed_pairs"], 1)

    def test_public_projection_preserves_facts_and_removes_private_fields(self):
        with tempfile.TemporaryDirectory() as temporary, tempfile.TemporaryDirectory() as exported:
            directory = self.snapshot(temporary)
            expected = gateway_analyze.analyze(directory)
            gateway_analyze.export_snapshot(directory, exported)
            self.assertEqual(gateway_analyze.analyze(exported), expected)
            for path in Path(exported).glob("*.json*"):
                self.assertNotIn("private-", path.read_text(encoding="utf-8"))
                self.assertNotIn("private.invalid", path.read_text(encoding="utf-8"))
            before = {path.name: sha(path.read_bytes()) for path in Path(exported).iterdir()}
            gateway_analyze.export_snapshot(directory, exported)
            self.assertEqual(before, {path.name: sha(path.read_bytes()) for path in Path(exported).iterdir()})


class AnalysisTests(unittest.TestCase):
    def test_intervals_resample_problems_deterministically(self):
        rows = []
        for index in range(18):
            rows.append({"cell_id": "sonnet|adaptive|low", "problem_id": f"p{index}", "passed": 3 if index < 9 else 0, "n": 3})
            rows.append({"cell_id": "sonnet|between_tools|low", "problem_id": f"p{index}", "passed": 3, "n": 3})
            rows.append({"cell_id": "opus|adaptive|low", "problem_id": f"p{index}", "passed": 3, "n": 3})
        cells = ["opus|adaptive|low", "sonnet|adaptive|low", "sonnet|between_tools|low"]
        first = coding_analyze.intervals(rows, cells)
        self.assertEqual(first, coding_analyze.intervals(rows, cells))
        self.assertEqual(first["cells"]["opus|adaptive|low"]["ci95"], [1.0, 1.0])
        self.assertAlmostEqual(first["cells"]["sonnet|adaptive|low"]["share"], 0.5)
        low, high = first["cells"]["sonnet|adaptive|low"]["ci95"]
        self.assertTrue(0.2 < low < 0.5 < high < 0.8)
        self.assertAlmostEqual(first["thinking"]["sonnet"]["difference"], -0.5)
        self.assertEqual(first["thinking"]["sonnet"]["problems_better_off"], 9)
        self.assertNotIn("opus", first["thinking"])


class JudgeExtractionTests(unittest.TestCase):
    def test_named_file_listing(self):
        text = "Here is the change.\n\nsrc/lib.rs\n```rust\nfn main() {}\n```\n"
        found, info = judge.extract_files(text, ["src/lib.rs"])
        self.assertEqual(found, {"src/lib.rs": "fn main() {}\n"})
        self.assertEqual(info["missing"], [])

    def test_basename_and_markup_around_the_name(self):
        text = "**`trinary.go`**\n```go\npackage trinary\n```\n"
        found, _ = judge.extract_files(text, ["trinary.go"])
        self.assertEqual(found, {"trinary.go": "package trinary\n"})

    def test_single_unnamed_block_for_a_single_file(self):
        found, _ = judge.extract_files("```python\nx = 1\n```", ["proverb.py"])
        self.assertEqual(found, {"proverb.py": "x = 1\n"})

    def test_no_code(self):
        found, info = judge.extract_files("I cannot do that.", ["a.py", "b.py"])
        self.assertEqual(found, {})
        self.assertEqual(info["missing"], ["a.py", "b.py"])

    def test_unclosed_block_is_counted(self):
        _, info = judge.extract_files("a.py\n```python\nx = 1\n", ["a.py"])
        self.assertEqual(info["unclosed"], 1)


def stream_body(scenario):
    usage = {"input_tokens": 10, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0, "output_tokens": 1,
             "output_tokens_details": {"thinking_tokens": 0}}
    events = [("message_start", {"type": "message_start", "message": {"id": "test-only", "model": "claude-haiku-5-5", "usage": usage}}),
              ("content_block_start", {"type": "content_block_start", "index": 0, "content_block": {"type": "thinking", "thinking": ""}}),
              ("content_block_delta", {"type": "content_block_delta", "index": 0, "delta": {"type": "signature_delta", "signature": "test-only"}}),
              ("content_block_stop", {"type": "content_block_stop", "index": 0}),
              ("content_block_start", {"type": "content_block_start", "index": 1, "content_block": {"type": "text", "text": ""}}),
              ("content_block_delta", {"type": "content_block_delta", "index": 1, "delta": {"type": "text_delta", "text": "Hello"}}),
              ("content_block_stop", {"type": "content_block_stop", "index": 1}),
              ("message_delta", {"type": "message_delta", "delta": {"stop_reason": "max_tokens" if scenario == "max_tokens" else "end_turn"},
                                 "usage": {"output_tokens": 5, "output_tokens_details": {"thinking_tokens": 4}}})]
    if scenario != "truncated":
        events.append(("message_stop", {"type": "message_stop"}))
    return "".join(f"event: {name}\ndata: {json.dumps(data)}\n\n" for name, data in events).encode("utf-8")


class StreamParserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import httpx  # noqa: F401
            import azure.identity  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("install coding-matrix/requirements.txt to test the stream parser")
        os.environ.setdefault("FOUNDRY_ANTHROPIC_BASE", "http://127.0.0.1:1/anthropic")
        import claude_api
        cls.api = claude_api

    def collect(self, scenario):
        received = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                received.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                if scenario == "http_429":
                    body, status, kind = json.dumps({"error": {"type": "rate_limit_error", "message": "test-only"}}).encode(), 429, "application/json"
                else:
                    body, status, kind = stream_body(scenario), 200, "text/event-stream"
                self.send_response(status)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("retry-after", "1")
                self.end_headers()
                self.wfile.write(body)

        class Tokens:
            def get(self):
                return "test-only"

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        original = self.api.BASE
        self.api.BASE = f"http://127.0.0.1:{server.server_port}/anthropic"
        client = self.api.new_client()
        try:
            body = {"model": "claude-haiku-5-5", "max_tokens": 64, "stream": True, "messages": [{"role": "user", "content": "test"}]}
            record = self.api.stream_message(client, Tokens(), body, deadline_s=30)
        finally:
            client.close()
            self.api.BASE = original
            server.shutdown()
            server.server_close()
            worker.join(timeout=5)
        self.assertEqual(len(received), 1)
        return record

    def test_complete_stream(self):
        record = self.collect("complete")
        self.assertEqual(record["status"], "completed")
        self.assertEqual(record["text"], "Hello")
        self.assertEqual(record["usage"]["output_tokens"], 5)
        self.assertEqual(record["usage"]["output_tokens_details"]["thinking_tokens"], 4)
        timing = record["timing"]
        for key in ("headers", "first_event", "message_start", "thinking_block_start", "first_signature", "first_text", "message_stop", "end"):
            self.assertIn(key, timing)
        self.assertNotIn("first_thinking_text", timing)
        self.assertLessEqual(timing["first_event"], timing["first_text"])
        self.assertLessEqual(timing["first_text"], timing["end"])
        self.assertEqual([b["type"] for b in record["blocks"]], ["thinking", "text"])
        self.assertTrue(record["blocks"][0]["signature"])

    def test_truncated_stream(self):
        self.assertEqual(self.collect("truncated")["status"], "stream_incomplete")

    def test_max_tokens_stream(self):
        self.assertEqual(self.collect("max_tokens")["status"], "max_tokens")

    def test_http_429(self):
        record = self.collect("http_429")
        self.assertEqual((record["status"], record["http_status"]), ("http_error", 429))
        self.assertEqual(record["error_body"]["error"]["type"], "rate_limit_error")
        self.assertEqual(record["headers"]["retry-after"], "1")


if __name__ == "__main__":
    unittest.main()
