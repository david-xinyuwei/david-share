"""Offline verification tests for Agents/Hyperlight-MXC-Sandbox-Landscape.

Uses only the Python standard library. Requires no network access, Azure sign-in,
Windows Hypervisor Platform, or installed third-party SDKs.
"""

from __future__ import annotations

import ast
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SMOKE_DIR = ROOT / "mxc-windows-smoke"
AIPC_DIR = ROOT / "AIPC-Hybrid-Agent-Framework-Evaluation"
AIPC_EVIDENCE_DIR = AIPC_DIR / "mxc" / "evidence"
AIPC_POLICIES_DIR = AIPC_DIR / "mxc" / "policies"


def read_text_auto(path: pathlib.Path) -> str:
    """Decode UTF-16 (LE/BE with BOM) or UTF-8 (with optional BOM) log/text files."""
    raw = path.read_bytes()
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16")
    return raw.decode("utf-8-sig")


def unwrap_ps_lines(text: str) -> str:
    """Join PowerShell 80-column hard-wrapped lines for substring assertions."""
    return text.replace("\r\n", "").replace("\n", "")


def is_valid_json_or_lfs_pointer(path: pathlib.Path) -> bool:
    """Return True when a .json file parses as JSON or is a valid Git LFS pointer."""
    text = read_text_auto(path)
    if text.startswith("version https://git-lfs.github.com/spec/v1"):
        return "oid sha256:" in text and "size " in text
    json.loads(text)
    return True


class TestArtifactInventory(unittest.TestCase):
    """Checks root smoke-test artifacts and merged AIPC chapter structure."""

    def test_root_smoke_logs_and_script_exist(self) -> None:
        expected = [
            "test_hyperlight_sandbox.py",
            "hyperlight-pip-install.log",
            "hyperlight-sandbox-direct-test.log",
            "hyperlight-wasm-install.log",
        ]
        for name in expected:
            path = ROOT / name
            self.assertTrue(path.is_file(), f"Missing root artifact: {name}")
            text = read_text_auto(path)
            self.assertGreater(len(text.strip()), 0, f"Empty root artifact: {name}")

    def test_mxc_windows_smoke_counts(self) -> None:
        self.assertTrue(SMOKE_DIR.is_dir())
        files = [p for p in SMOKE_DIR.iterdir() if p.is_file()]
        logs = [p for p in files if p.suffix == ".log"]
        jsons = [p for p in files if p.suffix == ".json"]
        scripts = [p for p in files if p.suffix in (".mjs", ".ps1")]
        root_logs = [p for p in ROOT.iterdir() if p.is_file() and p.suffix == ".log"]
        root_scripts = [p for p in ROOT.iterdir() if p.is_file() and p.suffix == ".py"]

        self.assertEqual(len(logs), 40)
        self.assertEqual(len(jsons), 7)
        self.assertEqual(len(scripts), 5)
        self.assertEqual(len(logs) + len(root_logs), 43)
        self.assertEqual(len(scripts) + len(root_scripts), 6)

    def test_json_files_valid_or_lfs_pointer(self) -> None:
        json_files = (
            sorted(SMOKE_DIR.glob("*.json"))
            + sorted(AIPC_POLICIES_DIR.glob("*.json"))
            + sorted(AIPC_EVIDENCE_DIR.glob("*.json"))
        )
        self.assertEqual(len(json_files), 7 + 13 + 18)
        for path in json_files:
            self.assertTrue(
                is_valid_json_or_lfs_pointer(path),
                f"Neither valid JSON nor valid Git LFS pointer: {path.relative_to(ROOT)}",
            )

    def test_aipc_chapter_structure(self) -> None:
        for rel in (
            "README.md",
            "README-CN.md",
            "requirements.txt",
            "mxc/scripts/Invoke-MXCDemo.ps1",
            "mxc/examples/win32_capability_probe.c",
        ):
            self.assertTrue((AIPC_DIR / rel).is_file(), f"Missing chapter file: {rel}")

        self.assertEqual(len(list((AIPC_DIR / "scenarios").glob("*.py"))), 9)
        self.assertEqual(len(list((AIPC_DIR / "portal").glob("*.py"))), 2)
        self.assertEqual(len(list((AIPC_DIR / "aipc").glob("*.py"))), 3)
        self.assertEqual(len(list(AIPC_POLICIES_DIR.glob("*.json"))), 13)
        self.assertEqual(len(list(AIPC_EVIDENCE_DIR.iterdir())), 35)


class TestPythonAstSyntax(unittest.TestCase):
    """Parses all root and merged-chapter Python files with ast.parse."""

    def test_root_python_parses_and_defines_six_tests(self) -> None:
        src = read_text_auto(ROOT / "test_hyperlight_sandbox.py")
        tree = ast.parse(src, filename="test_hyperlight_sandbox.py")
        imported = {
            alias.name
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and node.module == "hyperlight_sandbox"
            for alias in node.names
        }
        self.assertIn("Sandbox", imported)
        for idx in range(1, 7):
            self.assertIn(f"=== TEST {idx}:", src)

    def test_all_aipc_python_files_parse(self) -> None:
        py_files = sorted(AIPC_DIR.rglob("*.py"))
        self.assertEqual(len(py_files), 16)
        for path in py_files:
            src = read_text_auto(path)
            ast.parse(src, filename=str(path.relative_to(ROOT)))

    def test_sandbox_api_registers_four_host_tools(self) -> None:
        src = read_text_auto(AIPC_DIR / "portal" / "sandbox_api.py")
        tree = ast.parse(src, filename="portal/sandbox_api.py")
        funcs = {
            node.name
            for node in ast.walk(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        }
        expected_funcs = {
            "read_csv",
            "list_host_files",
            "host_system_info",
            "capture_screenshot",
            "run_sandbox",
            "run_codeact",
            "write_last_run",
            "write_last_codeact_run",
        }
        self.assertTrue(expected_funcs <= funcs, f"Missing functions: {expected_funcs - funcs}")


class TestSmokeEvidenceParity(unittest.TestCase):
    """Verifies Build 2026 BRK262 root smoke-test numbers against raw logs."""

    def test_processcontainer_echo_29ms(self) -> None:
        text = read_text_auto(SMOKE_DIR / "retest-02-processcontainer-echo.log")
        self.assertIn('"schema_version": "0.4.0-alpha"', text)
        self.assertIn("AppContainerSID: S-1-15-2-765016552-", text)
        self.assertIn("MXC_PROCESSCONTAINER_ECHO_ONLY_OK", text)
        self.assertIn("Runner completed in 29ms", text)
        self.assertIn("Exit code: 0 (0x00000000)", text)

    def test_processcontainer_basecontainer_and_python_node_blockers(self) -> None:
        base_log = read_text_auto(SMOKE_DIR / "retest-03-processcontainer-basecontainer.log")
        self.assertIn("E_NOTIMPL", base_log)
        self.assertIn("61389575", base_log)
        self.assertIn("61155944", base_log)

        sample04_log = read_text_auto(SMOKE_DIR / "retest-official-mxc-python-sample-04.log")
        self.assertIn("bfscfg.exe is not available on this Windows build", sample04_log)

        summary = read_text_auto(SMOKE_DIR / "retest-python-node-summary.log")
        self.assertIn("-1073741515", summary)
        self.assertIn("-1073741502", summary)
        self.assertIn("0x80070005", summary)

    def test_hyperlight_unikraft_221ms_and_numpy_pandas(self) -> None:
        setup_log = read_text_auto(SMOKE_DIR / "hyperlight-setup.log")
        self.assertIn("python-agent-driver-kernel:v0.9.0", unwrap_ps_lines(setup_log))
        self.assertIn("sparsified: 656 MiB on disk", setup_log)

        hl_log = read_text_auto(SMOKE_DIR / "retest-04-hyperlight.log")
        self.assertIn("MXC_HYPERLIGHT_OK", hl_log)
        self.assertIn("restore=0.0ms call=105.9ms exit=0", hl_log)
        self.assertIn("Runner completed in 221ms", hl_log)

        comp_log = read_text_auto(SMOKE_DIR / "retest-05-comprehensive.log")
        self.assertIn("MXC_HYPERLIGHT_COMPREHENSIVE_OK Python 3.12.0 on Unikraft", comp_log)
        self.assertIn("{'x': 10, 'y': 30}", comp_log)

    def test_hyperlight_sandbox_sdk_63_6ms_and_five_failures(self) -> None:
        pip_log = read_text_auto(ROOT / "hyperlight-pip-install.log")
        wasm_log = read_text_auto(ROOT / "hyperlight-wasm-install.log")
        direct_log = read_text_auto(ROOT / "hyperlight-sandbox-direct-test.log")

        self.assertIn("hyperlight_sandbox-0.4.0", pip_log)
        self.assertIn("hyperlight_sandbox_backend_wasm-0.4.0", wasm_log)
        self.assertIn("Sandbox created in 63.6 ms", direct_log)
        fail_lines = [
            line for line in direct_log.splitlines() if line.startswith("FAIL: ")
        ]
        self.assertEqual(len(fail_lines), 5)
        for line in fail_lines:
            self.assertIn("Surrogate process creation failed", line)

    def test_docs_results_keep_smoke_figures(self) -> None:
        for rel in ("docs/RESULTS.md", "docs/RESULTS_CN.md"):
            text = read_text_auto(ROOT / rel)
            for token in ("29 ms", "221 ms", "63.6 ms", "656 MiB", "26200"):
                self.assertIn(token, text, f"{token} missing from {rel}")


class TestAipcChapterEvidenceParity(unittest.TestCase):
    """Verifies AIPC Path A stateful Unikraft and Path B MXC 0.7 evidence."""

    def test_stateful_hyperlight_unikraft_4_turns(self) -> None:
        text = read_text_auto(
            AIPC_EVIDENCE_DIR / "fy27_hyperlight_unikraft_stateful_demo_20260629.log"
        )
        for expected in (
            "OsBuildNumber      : 26200",
            "ced2b301",
            "[init] runtime created in 62ms",
            "[36ms (includes initial restore: 152ms)]",
            "[3ms]",
            "[182ms]",
            "[11ms]",
            "x=42, z=84, df_sum=252",
            "All state persisted across 4 turns!",
        ):
            self.assertIn(expected, text)

    def test_mxc_07_probe_appcontainer_dacl_tier(self) -> None:
        raw = read_text_auto(AIPC_EVIDENCE_DIR / "mxc_sdk_0_7_probe_raw.txt").strip()
        data = json.loads(raw)
        self.assertEqual(data["tier"], "appcontainer-dacl")
        self.assertTrue(data["needsDaclAugmentation"])
        probes = data["probes"]
        self.assertTrue(probes["baseContainerApiPresent"])
        self.assertFalse(probes["bfscfgPresent"])
        self.assertFalse(probes["bfsCompiledIn"])
        ui_caps = probes["uiCapabilities"]
        self.assertEqual(len(ui_caps), 10)
        self.assertTrue(all(v is True for v in ui_caps.values()))

    def test_filesystem_policy_four_logs(self) -> None:
        self.assertIn("Access is denied", read_text_auto(AIPC_EVIDENCE_DIR / "fs_policy_01_baseline.log"))
        self.assertIn("MXC_FS_WRITE_ALLOWED", read_text_auto(AIPC_EVIDENCE_DIR / "fs_policy_02_readwrite_allowed.log"))
        self.assertIn(
            "DACL fallback requires write-DAC permission",
            unwrap_ps_lines(read_text_auto(AIPC_EVIDENCE_DIR / "fs_policy_03_readwrite_blocked.log")),
        )
        self.assertIn("Access is denied", read_text_auto(AIPC_EVIDENCE_DIR / "fs_policy_04_readonly.log"))

    def test_task_rbac_and_capability_catalog(self) -> None:
        summary = read_text_auto(AIPC_EVIDENCE_DIR / "task_rbac_policy_probe_summary.txt")
        for expected in (
            "host_exit=0",
            "host_pass=7",
            "host_fail=2",
            "text_exit=-1073741502",
            "drawing_exit=0",
            "verdict_text_restricted=True",
            "verdict_drawing_ran=True",
            "verdict_capability_delta=True",
        ):
            self.assertIn(expected, summary)

        catalog = read_text_auto(AIPC_EVIDENCE_DIR / "capability_catalog_summary.md")
        rows = [
            [cell.strip() for cell in line.strip().strip("|").split("|")]
            for line in catalog.splitlines()
            if line.startswith("| ") and not line.startswith("| Capability probe")
        ]
        self.assertEqual(len(rows), 9)
        self.assertEqual(sum(1 for r in rows if r[1] == "PASS"), 7)
        self.assertEqual(sum(1 for r in rows if r[2] == "PROCESS_BLOCKED(-1073741502)"), 9)
        self.assertEqual(sum(1 for r in rows if r[3] == "PASS"), 4)
        self.assertEqual(sum(1 for r in rows if r[4] == "PASS"), 4)

    def test_singlevar_matrix_all_seven_columns_identical(self) -> None:
        matrix = read_text_auto(AIPC_EVIDENCE_DIR / "singlevar_capability_matrix.md")
        rows = [
            [cell.strip() for cell in line.strip().strip("|").split("|")]
            for line in matrix.splitlines()
            if line.startswith("| ") and not line.startswith("| Capability probe")
        ]
        self.assertEqual(len(rows), 9)
        pass_rows = 0
        fail_rows = 0
        for row in rows:
            values = row[1:]
            self.assertEqual(len(values), 7)
            self.assertEqual(len(set(values)), 1, f"Row diverged across single-var columns: {row}")
            if values[0] == "✅":
                pass_rows += 1
            elif values[0] == "❌":
                fail_rows += 1
        self.assertEqual(pass_rows, 4)
        self.assertEqual(fail_rows, 5)


class TestReadmeAndProbeParity(unittest.TestCase):
    """Checks README/docs presence, C probe completeness, and result-number parity."""

    def test_readme_pair_and_docs_exist(self) -> None:
        for rel in (
            "README.md",
            "README-CN.md",
            "docs/RESULTS.md",
            "docs/RESULTS_CN.md",
            "docs/TESTING.md",
            "docs/TESTING_CN.md",
        ):
            self.assertTrue((ROOT / rel).is_file(), f"Missing documentation file: {rel}")

    def test_win32_capability_probe_defines_nine_probes(self) -> None:
        src = read_text_auto(AIPC_DIR / "mxc" / "examples" / "win32_capability_probe.c")
        calls = re.findall(r"\bprobe_[a-z_]+\(\);", src)
        self.assertEqual(len(calls), 9)

    def test_readme_key_numbers_backed_by_logs_or_docs(self) -> None:
        readme = read_text_auto(ROOT / "README.md")
        evidence_corpus = "\n".join(
            [
                read_text_auto(SMOKE_DIR / "retest-02-processcontainer-echo.log"),
                read_text_auto(SMOKE_DIR / "retest-03-processcontainer-basecontainer.log"),
                read_text_auto(SMOKE_DIR / "retest-04-hyperlight.log"),
                read_text_auto(SMOKE_DIR / "retest-05-comprehensive.log"),
                read_text_auto(SMOKE_DIR / "hyperlight-setup.log"),
                read_text_auto(SMOKE_DIR / "retest-python-node-summary.log"),
                read_text_auto(ROOT / "hyperlight-sandbox-direct-test.log"),
                read_text_auto(AIPC_EVIDENCE_DIR / "fy27_hyperlight_unikraft_stateful_demo_20260629.log"),
                read_text_auto(AIPC_EVIDENCE_DIR / "task_rbac_policy_probe_summary.txt"),
                read_text_auto(AIPC_EVIDENCE_DIR / "capability_catalog_summary.md"),
                read_text_auto(AIPC_EVIDENCE_DIR / "singlevar_capability_matrix.md"),
                read_text_auto(AIPC_EVIDENCE_DIR / "mxc_sdk_0_7_probe_raw.txt"),
                read_text_auto(ROOT / "docs" / "RESULTS.md"),
                read_text_auto(AIPC_DIR / "README.md"),
            ]
        )
        for num in ("29", "221", "105.9", "656", "63.6", "62", "152", "182", "252", "1073741502", "26200"):
            self.assertIn(num, readme, f"Expected key number {num} in README.md")
            self.assertIn(num, evidence_corpus, f"Expected key number {num} in evidence files")


if __name__ == "__main__":
    unittest.main()
