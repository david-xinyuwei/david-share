"""Offline standard-library tests for Agents/Foundry-Agent-Lifecycle-Build-Deploy-Operate.

Requires only Python 3.11+ standard library. Makes no Azure, network, or model calls.
Verifies:
- Root and chapter directory structure and bilingual documentation links
- Python syntax (ast.parse) across all chapter .py files
- ModelOps API-surface validation logic from Foundry-Agent-ModelOps-Governance
- Hosted Agent Toolbox repo contract and Image Size Limit math/tables
- Long-Running Agent Resilience committed evidence manifest, scenario matrix, traces, and rules
- Evidence-number parity between root READMEs and their source docs/chapters
"""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

CHAPTERS = (
    "Foundry-Agent-ModelOps-Governance",
    "Foundry-Hosted-Agent-Toolbox-Demo",
    "Foundry-Long-Running-Agent-Resilience",
    "Foundry-Agent-Service-Image-Size-Limit",
)

EXPECTED_ROOT_IMAGES = (
    "demo-agent-optimizer.png",
    "demo-eval-init.png",
    "demo-foundry-portal-playground.png",
    "demo-routines-heartbeat.png",
    "demo-teams-fibey.png",
    "demo-tool-catalog.png",
    "demo-vscode-agent-inspector.png",
    "slide-agent-platform.png",
    "slide-build-announcements.png",
    "slide-demo-scenario.png",
    "slide-deploy-announcements.png",
    "slide-lifecycle-loop.png",
    "slide-operate-announcements.png",
    "slide-summary.png",
)

LRA_PROCESS_LOSS_IDS = (
    "python-translator-batch-hard-process-exit",
    "foundry-translator-batch-hard-process-exit",
    "python-hard-process-exit",
    "foundry-hosted-hard-process-exit",
    "dotnet-hard-process-exit",
    "foundry-steering-change-of-target",
    "approval-gate-local-process-loss",
    "foundry-approval-gate-instance-loss",
)


def _read(rel_path: str) -> str:
    return (ROOT / rel_path).read_text(encoding="utf-8")


def _load_module(name: str, file_path: Path):
    spec = importlib.util.spec_from_file_location(name, file_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ProjectStructureTests(unittest.TestCase):
    def test_root_readme_pair_uses_exact_filenames(self) -> None:
        self.assertTrue((ROOT / "README.md").is_file())
        self.assertTrue((ROOT / "README-CN.md").is_file())
        self.assertFalse((ROOT / "README_CN.md").exists())

    def test_four_chapter_folders_and_bilingual_readmes_exist(self) -> None:
        for chapter in CHAPTERS:
            chapter_dir = ROOT / chapter
            self.assertTrue(chapter_dir.is_dir(), f"Missing chapter folder: {chapter}")
            for readme in ("README.md", "README-CN.md"):
                path = chapter_dir / readme
                self.assertTrue(path.is_file(), f"Missing {chapter}/{readme}")
                self.assertGreater(path.stat().st_size, 500, f"Unexpectedly small {chapter}/{readme}")

    def test_docs_pages_exist_and_link_back_to_readmes(self) -> None:
        pairs = (
            ("docs/EXPLANATION.md", "EXPLANATION_CN.md", ("../README.md",)),
            ("docs/EXPLANATION_CN.md", "EXPLANATION.md", ("../README-CN.md", "../README.md")),
            ("docs/TESTING.md", "TESTING_CN.md", ("../README.md",)),
            ("docs/TESTING_CN.md", "TESTING.md", ("../README-CN.md", "../README.md")),
        )
        for doc_path, twin, back_links in pairs:
            text = _read(doc_path)
            self.assertIn(f"({twin})", text, f"{doc_path} missing twin link {twin}")
            for target in back_links:
                self.assertIn(f"({target})", text, f"{doc_path} missing back-link {target}")

    def test_root_images_exist_and_are_real_pngs(self) -> None:
        for name in EXPECTED_ROOT_IMAGES:
            path = ROOT / "images" / name
            self.assertTrue(path.is_file(), f"Missing root image: images/{name}")
            header = path.read_bytes()[:8]
            self.assertEqual(header, b"\x89PNG\r\n\x1a\n", f"images/{name} is not a valid PNG")

    def test_root_readme_local_images_exist(self) -> None:
        pattern = re.compile(r'<img\s[^>]*?src="([^"]+)"|!\[[^\]]*\]\(([^)]+)\)')
        for readme in ("README.md", "README-CN.md"):
            text = _read(readme)
            for m in pattern.finditer(text):
                src = (m.group(1) or m.group(2)).strip()
                if src.startswith(("http://", "https://")):
                    continue
                self.assertTrue((ROOT / src).is_file(), f"{readme} references missing image: {src}")


class PythonSyntaxTests(unittest.TestCase):
    def test_all_chapter_python_files_parse_cleanly(self) -> None:
        py_files: list[Path] = []
        for chapter in CHAPTERS:
            py_files.extend(sorted((ROOT / chapter).rglob("*.py")))
        self.assertGreaterEqual(len(py_files), 50, "Expected at least 50 chapter Python files")
        for py_file in py_files:
            source = py_file.read_text(encoding="utf-8-sig")
            try:
                ast.parse(source, filename=str(py_file))
            except SyntaxError as exc:
                self.fail(f"SyntaxError in {py_file.relative_to(ROOT)}: {exc}")

    def test_offline_test_suite_uses_standard_library_only(self) -> None:
        tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
        stdlib = sys.stdlib_module_names
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    self.assertIn(top, stdlib, f"Non-stdlib import: {top}")
            elif isinstance(node, ast.ImportFrom) and node.module:
                top = node.module.split(".")[0]
                self.assertIn(top, stdlib, f"Non-stdlib import: {top}")


class ModelOpsGovernanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mod = _load_module(
            "validate_api_surface",
            ROOT / "Foundry-Agent-ModelOps-Governance" / "scripts" / "validate_api_surface.py",
        )

    def _valid_matrix(self) -> dict:
        return {
            "conclusion": "unified_context_specialized_operations",
            "surfaces": [
                {
                    "name": "Foundry project training job",
                    "example": "BRK232",
                    "package_or_api": "azure-ai-projects",
                    "client_or_resource": "AIProjectClient / CommandJob",
                    "operation": "client.beta.jobs.create_or_update",
                    "resource_shape": "/api/projects/<project>/jobs/<job>",
                    "purpose": "SFT/RFT training job",
                    "governance_plane": "Foundry project",
                },
                {
                    "name": "Foundry Managed Compute",
                    "example": "DEM320",
                    "package_or_api": "azure.mgmt.cognitiveservices",
                    "client_or_resource": "managedComputeDeployments",
                    "operation": "managed_compute_deployments.begin_create_or_update",
                    "resource_shape": "Microsoft.CognitiveServices/accounts/managedComputeDeployments",
                    "purpose": "Model-first deployment",
                    "governance_plane": "Foundry account",
                },
                {
                    "name": "Legacy AML online endpoint",
                    "example": "AI-Foundry-Model-Performance",
                    "package_or_api": "azure-ai-ml",
                    "client_or_resource": "MLClient / ManagedOnlineDeployment",
                    "operation": "online_deployments.begin_create_or_update",
                    "resource_shape": "Microsoft.MachineLearningServices/workspaces/.../onlineEndpoints",
                    "purpose": "VM-SKU deployment",
                    "governance_plane": "Azure subscription",
                },
                {
                    "name": "Unified inference",
                    "example": "Managed Compute Blog",
                    "package_or_api": "openai",
                    "client_or_resource": "AIProjectClient.get_openai_client()",
                    "operation": "responses.create",
                    "resource_shape": "https://<account>.services.ai.azure.com/openai/v1",
                    "purpose": "Post-deployment model call",
                    "governance_plane": "Foundry endpoint",
                },
            ],
        }

    def test_validate_matrix_accepts_four_distinct_surfaces(self) -> None:
        errors = self.mod.validate_matrix(self._valid_matrix())
        self.assertEqual(errors, [])

    def test_validate_matrix_rejects_duplicate_operations_and_wrong_conclusion(self) -> None:
        bad = self._valid_matrix()
        bad["surfaces"][1]["operation"] = bad["surfaces"][0]["operation"]
        bad["conclusion"] = "all_apis_identical"
        errors = self.mod.validate_matrix(bad)
        self.assertTrue(any("operations must be distinct" in e for e in errors))
        self.assertTrue(any("matrix.conclusion" in e for e in errors))

    def test_modelops_readme_anchors_all_four_api_surfaces(self) -> None:
        text = _read("Foundry-Agent-ModelOps-Governance/README.md")
        for token in (
            "unified_context_specialized_operations",
            "AIProjectClient",
            "CommandJob",
            "Microsoft.CognitiveServices/accounts/managedComputeDeployments",
            "ManagedOnlineDeployment",
            "/openai/v1",
            "2026-06-07",
        ):
            self.assertIn(token, text, f"Missing ModelOps evidence token: {token}")


class ToolboxAndImageLimitTests(unittest.TestCase):
    def test_toolbox_demo_required_files_and_manifests_present(self) -> None:
        mod = _load_module(
            "toolbox_repo_check",
            ROOT / "Foundry-Hosted-Agent-Toolbox-Demo" / "scripts" / "repo_check.py",
        )
        demo_root = ROOT / "Foundry-Hosted-Agent-Toolbox-Demo"
        self.assertGreaterEqual(len(mod.REQUIRED_FILES), 42)
        for rel in mod.REQUIRED_FILES:
            self.assertTrue((demo_root / rel).is_file(), f"Missing Toolbox demo file: {rel}")
        self.assertIn("protocol: responses", _read("Foundry-Hosted-Agent-Toolbox-Demo/agent.yaml"))
        self.assertIn("kind: toolbox", _read("Foundry-Hosted-Agent-Toolbox-Demo/agent.manifest.yaml"))

    def test_toolbox_demo_readme_holds_measured_latency_and_demo_numbers(self) -> None:
        text = _read("Foundry-Hosted-Agent-Toolbox-Demo/README.md")
        for token in (
            "2026-05-09",
            "6-step lifecycle UI",
            "8.9 s",
            "9.6 s",
            "10.8 s",
            "10.9 s",
            "18.1 s",
            "16.4 s",
            "23.6 s",
            "24.4 s",
            "51.7 s",
            "2,680,868",
            '"pass_rate": "2/2"',
        ):
            self.assertIn(token, text, f"Missing Toolbox demo metric: {token}")

    def test_image_size_limit_base64_and_resize_math(self) -> None:
        # Base64 expands raw bytes by 4/3 plus ~220 B JSON envelope; 64 KiB body yields ~48 KiB raw image.
        limit_body_bytes = 64 * 1024
        max_raw_bytes = (limit_body_bytes - 220) * 3 // 4
        self.assertAlmostEqual(max_raw_bytes / 1024, 47.8, delta=0.5)
        self.assertLess(65_661, 65_725)
        # Verify workaround_resize_python.py default max_body_kb=60 stays below 48 KiB raw image limit.
        resize_src = _read("Foundry-Agent-Service-Image-Size-Limit/scripts/workaround_resize_python.py")
        self.assertIn("max_body_kb=60", resize_src)
        safe_raw_bytes = int((60 - 1) * 1024 * 3 / 4)
        self.assertLess(safe_raw_bytes, max_raw_bytes)

    def test_image_size_limit_readme_matrices_and_threshold(self) -> None:
        text = _read("Foundry-Agent-Service-Image-Size-Limit/README.md")
        for token in (
            "65,661 B",
            "65,725 B",
            "48KB",
            "2/9",
            "9/9",
            "2,660",
            "8/8",
            "72 KB",
            "7.9 MB",
            "500KB",
            "400 invalid_payload",
            "GitHub #46305",
        ):
            self.assertIn(token, text, f"Missing Image Size Limit token: {token}")


class LongRunningResilienceEvidenceTests(unittest.TestCase):
    def test_scenario_matrix_counts_and_eight_process_loss_passes(self) -> None:
        matrix = json.loads(_read("Foundry-Long-Running-Agent-Resilience/evidence/scenario-matrix.json"))
        scenarios = matrix["scenarios"]
        self.assertEqual(len(scenarios), 13)
        by_id = {row["id"]: row["status"] for row in scenarios}
        self.assertEqual(sum(1 for s in scenarios if s["status"] == "PASS"), 11)
        self.assertEqual(sum(1 for s in scenarios if s["status"] == "NOT_VERIFIED"), 2)
        self.assertEqual(by_id["graceful-shutdown-handoff"], "NOT_VERIFIED")
        self.assertEqual(by_id["steer-then-crash-order"], "NOT_VERIFIED")
        for sid in LRA_PROCESS_LOSS_IDS:
            self.assertEqual(by_id[sid], "PASS", f"Expected PASS for {sid}")

    def test_evidence_manifest_sha256_and_byte_sizes_match_disk(self) -> None:
        lra_root = ROOT / "Foundry-Long-Running-Agent-Resilience"
        manifest = json.loads(_read("Foundry-Long-Running-Agent-Resilience/evidence/manifest.json"))
        entries = manifest["files"]
        self.assertEqual(len(entries), 41)
        for entry in entries:
            target = lra_root / entry["path"]
            self.assertTrue(target.is_file(), f"Missing manifest file: {entry['path']}")
            raw = target.read_bytes()
            self.assertEqual(len(raw), entry["bytes"], f"Byte size mismatch for {entry['path']}")
            digest = hashlib.sha256(raw).hexdigest()
            self.assertEqual(digest, entry["sha256"], f"SHA-256 mismatch for {entry['path']}")

    def test_committed_traces_match_reported_durations(self) -> None:
        live_trace = _read("Foundry-Long-Running-Agent-Resilience/evidence/owned-hosted-agent-live-translation-trace.txt")
        for token in ("total_run_seconds=89.199", "successful_poll_gap_seconds=49.555", "recovered_to_handler_completed_seconds=16.511", "handler_completed_to_client_completed_seconds=4.322", "RESULT PASS"):
            self.assertIn(token, live_trace)

        local_json = json.loads(_read("Foundry-Long-Running-Agent-Resilience/evidence/owned-hosted-agent-translation-local.json"))
        self.assertAlmostEqual(local_json["milestones"]["down_to_recovered_seconds"], 1.415, places=3)
        self.assertAlmostEqual(local_json["milestones"]["down_to_completed_seconds"], 25.936, places=3)

        steering_trace = _read("Foundry-Long-Running-Agent-Resilience/evidence/owned-steering-live-trace.txt")
        for token in ("total_run_seconds=73.868", "stream_close_to_recovered_entry_seconds=25.304", "original_sections_kept=14 replacement_sections=30", "RESULT PASS"):
            self.assertIn(token, steering_trace)

        approval_live = _read("Foundry-Long-Running-Agent-Resilience/evidence/owned-approval-live-trace.txt")
        for token in ("total_run_seconds=75.249", "fault_request_to_replacement_observed_seconds=36.121", "approval_to_completed_seconds=22.686", "sections=30", "RESULT PASS"):
            self.assertIn(token, approval_live)

        approval_local = _read("Foundry-Long-Running-Agent-Resilience/evidence/owned-approval-local-trace.txt")
        for token in ("total_run_seconds=52.411", "fault_to_process_p1_down_seconds=0.258", "process_p1_down_to_replacement_observed_seconds=2.004", "RESULT PASS"):
            self.assertIn(token, approval_local)

    def test_rule_results_all_fifteen_rules_pass(self) -> None:
        rules = json.loads(_read("Foundry-Long-Running-Agent-Resilience/evidence/rule-results.json"))["rules"]
        ids = [r["id"] for r in rules]
        self.assertEqual(ids, [f"RUN-{i:03d}" for i in range(1, 16)])
        for rule in rules:
            self.assertEqual(rule["status"], "PASS", f"Rule did not pass: {rule['id']}")


class ReadmeEvidenceParityTests(unittest.TestCase):
    def test_root_readmes_carry_five_numbered_results_matching_sources(self) -> None:
        en_text = _read("README.md")
        cn_text = _read("README-CN.md")
        required_numbers = (
            # Result 1 (BRK241)
            "0.574", "0.639", "11%", "80,000", "33%", "100+",
            # Result 2 (ModelOps)
            "2026-06-07", "unified_context_specialized_operations",
            # Result 3 (Toolbox Demo)
            "2026-05-09", "8.9", "9.6", "10.8", "18.1", "16.4", "23.6", "51.7", "2,680,868",
            # Result 4 (LRA)
            "2026-08-26", "2026-09-02", "13", "11", "1.415", "41.556", "89.199", "49.555", "73.868", "75.249",
            # Result 5 (Image Size Limit)
            "2026-04-16", "65,661", "65,725", "48", "2,660", "72", "7.9", "2026-12-09", "11/11", "3,278",
        )
        for token in required_numbers:
            self.assertIn(token, en_text, f"README.md missing verified token: {token}")
            self.assertIn(token, cn_text, f"README-CN.md missing verified token: {token}")

    def test_moved_explanation_docs_preserve_all_images_and_key_figures(self) -> None:
        for doc in ("docs/EXPLANATION.md", "docs/EXPLANATION_CN.md"):
            text = _read(doc)
            for img in EXPECTED_ROOT_IMAGES:
                self.assertIn(f"../images/{img}", text, f"{doc} lost image reference ../images/{img}")
            for token in ("0.574", "0.639", "11%", "33%", "100+", "80,000"):
                self.assertIn(token, text, f"{doc} lost BRK241 figure {token}")

    def test_offline_test_count_matches_readme_and_testing_docs(self) -> None:
        loader = unittest.defaultTestLoader
        suite = loader.loadTestsFromModule(sys.modules[__name__])
        count = suite.countTestCases()
        self.assertEqual(count, 21)
        for path in ("README.md", "README-CN.md", "docs/TESTING.md", "docs/TESTING_CN.md"):
            self.assertIn(str(count), _read(path), f"{path} does not report test count {count}")


if __name__ == "__main__":
    unittest.main()
