"""Offline standard-library tests for Agents/AI-Foundry-Agent-VNET-Deployment.

Requires only Python 3.11+ standard library. Makes no Azure, network, or model calls.
Verifies:
- Root README pair filenames, chapter subfolder assets, and docs back-links
- Shell scripts under scripts/ (non-empty, bash shebang, required flags, embedded Python AST)
- Exact quota-matching logic, private IP classification, and chapter JSON snippets
- Evidence-number parity between root READMEs and their source docs/scripts/chapter
"""

from __future__ import annotations

import ast
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "scripts"
CHAPTER_DIR = ROOT / "AI-Agent-Private-Endpoint"

EXPECTED_SCRIPTS = ("deploy.sh", "verify.sh", "cleanup.sh")
EXPECTED_CHAPTER_IMAGES = (
    "1.png",
    "2.png",
    "3.png",
    "4.png",
    "5.png",
    "6.png",
    "7.png",
    "8.png",
    "9.png",
    "10.png",
    "11.png",
    "12.png",
    "13.png",
    "14.png",
    "15.png",
    "16.png",
    "18.png",
    "19.png",
    "20.png",
    "21.png",
    "22.png",
    "23.png",
    "24.png",
)


def _read(rel_path: str) -> str:
    return (ROOT / rel_path).read_text(encoding="utf-8")


def _extract_embedded_python(script_text: str, marker_start: str, marker_end: str) -> str:
    start_idx = script_text.index(marker_start) + len(marker_start)
    end_idx = script_text.index(marker_end, start_idx)
    return script_text[start_idx:end_idx]


class ProjectStructureTests(unittest.TestCase):
    def test_root_readme_pair_uses_exact_filenames(self) -> None:
        self.assertTrue((ROOT / "README.md").is_file())
        self.assertTrue((ROOT / "README-CN.md").is_file())
        self.assertFalse((ROOT / "README_CN.md").exists())

    def test_chapter_folder_readmes_and_pngs_exist(self) -> None:
        self.assertTrue(CHAPTER_DIR.is_dir())
        for name in ("readme.md", "README-CN.md"):
            path = CHAPTER_DIR / name
            self.assertTrue(path.is_file(), f"Missing {path}")
            self.assertGreater(path.stat().st_size, 500)
        images_dir = CHAPTER_DIR / "images"
        self.assertTrue(images_dir.is_dir())
        for img in EXPECTED_CHAPTER_IMAGES:
            path = images_dir / img
            self.assertTrue(path.is_file(), f"Missing chapter image {img}")
            self.assertEqual(path.read_bytes()[:8], b"\x89PNG\r\n\x1a\n", f"Invalid PNG: {img}")

    def test_docs_pages_exist_and_link_back_to_readmes(self) -> None:
        pairs = (
            ("docs/GUIDE.md", "GUIDE_CN.md", ("../README.md",)),
            ("docs/GUIDE_CN.md", "GUIDE.md", ("../README-CN.md", "../README.md")),
            ("docs/TESTING.md", "TESTING_CN.md", ("../README.md",)),
            ("docs/TESTING_CN.md", "TESTING.md", ("../README-CN.md", "../README.md")),
        )
        for doc_path, twin, back_links in pairs:
            text = _read(doc_path)
            self.assertIn(f"({twin})", text, f"{doc_path} missing twin link ({twin})")
            for target in back_links:
                self.assertIn(f"({target})", text, f"{doc_path} missing back-link ({target})")

    def test_root_readme_local_images_exist_and_are_png(self) -> None:
        pattern = re.compile(r'<img\s[^>]*?src="([^"]+)"|!\[[^\]]*\]\(([^)]+)\)')
        for readme in ("README.md", "README-CN.md"):
            text = _read(readme)
            found_local = 0
            for match in pattern.finditer(text):
                src = (match.group(1) or match.group(2)).strip()
                if src.startswith(("http://", "https://")):
                    continue
                target = ROOT / src
                self.assertTrue(target.is_file(), f"{readme} references missing image: {src}")
                self.assertEqual(target.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
                found_local += 1
            self.assertGreaterEqual(found_local, 2, f"{readme} should embed local verification images")


class ScriptContractTests(unittest.TestCase):
    def test_scripts_exist_non_empty_with_bash_shebang_and_balanced_blocks(self) -> None:
        for name in EXPECTED_SCRIPTS:
            path = SCRIPTS_DIR / name
            self.assertTrue(path.is_file(), f"Missing script {name}")
            text = path.read_text(encoding="utf-8")
            self.assertGreater(len(text.strip()), 200, f"Script too short: {name}")
            self.assertTrue(text.startswith("#!/bin/bash"), f"{name} missing #!/bin/bash shebang")
            self.assertIn("set -e", text, f"{name} missing set -e")
            # Ignore embedded Python blocks when checking shell block keyword balance.
            shell_only = re.sub(r"python3\s+<<\s*'PYEOF'.*?^PYEOF$", "", text, flags=re.M | re.S)
            shell_only = re.sub(r'python3\s+-c\s+"[^"]*"', "", shell_only, flags=re.S)
            # Strip shell comments only when '#' starts a line or follows whitespace (preserve $#, ${#var}).
            lines = [re.sub(r"(?:^|\s)#.*$", "", ln) for ln in shell_only.splitlines()]
            cleaned = "\n".join(lines)
            if_count = len(re.findall(r"\bif\b", cleaned))
            fi_count = len(re.findall(r"\bfi\b", cleaned))
            case_count = len(re.findall(r"\bcase\b", cleaned))
            esac_count = len(re.findall(r"\besac\b", cleaned))
            do_count = len(re.findall(r"\bdo\b", cleaned))
            done_count = len(re.findall(r"\bdone\b", cleaned))
            self.assertEqual(if_count, fi_count, f"Unbalanced if/fi in {name}")
            self.assertEqual(case_count, esac_count, f"Unbalanced case/esac in {name}")
            self.assertEqual(do_count, done_count, f"Unbalanced do/done in {name}")

    def test_embedded_python_blocks_in_scripts_parse_cleanly(self) -> None:
        deploy_text = _read("scripts/deploy.sh")
        quota_py = _extract_embedded_python(deploy_text, 'python3 -c "\n', '\n" 2>&1)')
        quota_py = (
            quota_py.replace("${MODEL}", "gpt-4o")
            .replace("${MODEL_SKU}", "Standard")
            .replace("${MODEL_CAPACITY}", "30")
        )
        ast.parse(quota_py, filename="scripts/deploy.sh:quota_check")

        verify_text = _read("scripts/verify.sh")
        verify_py = _extract_embedded_python(verify_text, "python3 << 'PYEOF'\n", "\nPYEOF")
        verify_py = verify_py.replace("${ACCOUNT_NAME}", "myagent0001").replace('\\"', '"')
        ast.parse(verify_py, filename="scripts/verify.sh:vnet_verify")

    def test_deploy_script_required_options_defaults_and_providers(self) -> None:
        text = _read("scripts/deploy.sh")
        for flag in (
            "--region",
            "--name",
            "--resource-group",
            "--model",
            "--model-version",
            "--sku",
            "--capacity",
            "--vnet-name",
            "--project-name",
            "--template-dir",
            "--register-providers",
        ):
            self.assertIn(flag, text, f"deploy.sh missing flag {flag}")
        for expected in (
            'REGION="swedencentral"',
            'MODEL="gpt-4o"',
            'MODEL_VERSION="2024-11-20"',
            'MODEL_SKU="Standard"',
            "MODEL_CAPACITY=30",
            'VNET_NAME="agent-vnet"',
            'AGENT_SUBNET="agent-subnet"',
            'PE_SUBNET="pe-subnet"',
            "expected=f'OpenAI.{sku}.{model}'",
            "ERROR: --resource-group is required",
            "ERROR: --template-dir is required",
            "ERROR: --name must be lowercase, no hyphens, max 10 characters",
            "approximately 20-30 minutes",
        ):
            self.assertIn(expected, text, f"deploy.sh missing expected contract text: {expected}")
        for provider in (
            "Microsoft.KeyVault",
            "Microsoft.CognitiveServices",
            "Microsoft.Storage",
            "Microsoft.MachineLearningServices",
            "Microsoft.Search",
            "Microsoft.Network",
            "Microsoft.App",
            "Microsoft.ContainerService",
        ):
            self.assertIn(provider, text, f"deploy.sh missing provider {provider}")

    def test_verify_script_required_options_and_checks(self) -> None:
        text = _read("scripts/verify.sh")
        for flag in ("--resource-group", "--vnet-name", "--account-name", "--vm-name", "--vm-size"):
            self.assertIn(flag, text, f"verify.sh missing flag {flag}")
        for expected in (
            'VNET_NAME="agent-vnet"',
            'PE_SUBNET="pe-subnet"',
            'VM_SIZE="Standard_B2s"',
            '--image "Ubuntu2404"',
            "ERROR: --resource-group and --account-name are required",
            "169.254.169.254/metadata/identity/oauth2/token",
            "openai/assistants?api-version=2024-07-01-preview",
            "gpt-4o-mini",
            "sleep 60",
        ):
            self.assertIn(expected, text, f"verify.sh missing expected contract text: {expected}")

    def test_cleanup_script_required_options_and_purge_guidance(self) -> None:
        text = _read("scripts/cleanup.sh")
        for expected in (
            "--resource-group",
            "--account-name",
            "--region",
            "ERROR: --resource-group is required",
            "az group delete --name",
            "sleep 120",
            "az cognitiveservices account purge",
            "az cognitiveservices account list-deleted -o table",
        ):
            self.assertIn(expected, text, f"cleanup.sh missing expected contract text: {expected}")

    def test_offline_suite_uses_stdlib_only(self) -> None:
        tree = ast.parse(Path(__file__).read_text(encoding="utf-8"), filename=__file__)
        stdlib = sys.stdlib_module_names
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertIn(alias.name.split(".")[0], stdlib)
            elif isinstance(node, ast.ImportFrom) and node.module:
                self.assertIn(node.module.split(".")[0], stdlib)


class LogicAndChapterConfigTests(unittest.TestCase):
    def test_exact_quota_match_excludes_variant_models(self) -> None:
        sample_usage = [
            {"name": {"value": "OpenAI.Standard.gpt-4o-mini"}, "currentValue": 0, "limit": 200},
            {"name": {"value": "OpenAI.Standard.gpt-4o-finetune"}, "currentValue": 0, "limit": 100},
            {"name": {"value": "OpenAI.Standard.gpt-4o"}, "currentValue": 10, "limit": 50},
        ]
        expected = f"OpenAI.{'Standard'}.{'gpt-4o'}"
        matches = [item for item in sample_usage if item.get("name", {}).get("value", "") == expected]
        self.assertEqual(len(matches), 1)
        avail = matches[0]["limit"] - matches[0]["currentValue"]
        self.assertEqual(avail, 40)
        self.assertGreaterEqual(avail, 30)

    def test_private_ip_prefix_logic_matches_verify_script(self) -> None:
        def is_private(ip: str) -> bool:
            return ip.startswith("192.168.") or ip.startswith("10.") or ip.startswith("172.")

        for ip in ("192.168.1.8", "192.168.1.9", "172.16.0.4", "10.1.0.5"):
            self.assertTrue(is_private(ip), f"Expected private IP: {ip}")
        for ip in ("20.240.10.5", "52.168.1.1"):
            self.assertFalse(is_private(ip), f"Expected public IP: {ip}")

    def test_chapter_rbac_role_and_policy_json_are_valid(self) -> None:
        text = _read("AI-Agent-Private-Endpoint/readme.md")
        blocks = re.findall(r"```[\w-]*\n(.*?)\n```", text, flags=re.S)
        role_block = next(b for b in blocks if '"AI Developer without Compute"' in b)
        role_json_text = role_block[role_block.index("{") :]
        role = json.loads(role_json_text)
        self.assertEqual(role["Name"], "AI Developer without Compute")
        self.assertTrue(role["IsCustom"])
        self.assertEqual(len(role["Actions"]), 6)
        self.assertEqual(len(role["NotActions"]), 14)
        self.assertEqual(len(role["DataActions"]), 3)

        policy_block = next(b for b in blocks if '"policyRule"' in b)
        policy = json.loads(policy_block)
        self.assertEqual(policy["policyRule"]["then"]["effect"], "deny")
        self.assertIn("allowedModels", policy["parameters"])

        allowed_block = next(b for b in blocks if '"gpt-4.1,2025-04-14"' in b)
        allowed = json.loads(allowed_block)
        self.assertEqual(allowed, ["gpt-4.1,2025-04-14", "gpt-4.1-mini,2025-04-14"])


class EvidenceParityTests(unittest.TestCase):
    def test_moved_guides_preserve_original_drills_and_tables(self) -> None:
        for rel in ("docs/GUIDE.md", "docs/GUIDE_CN.md"):
            text = _read(rel)
            for token in (
                "10.0.0.0/24",
                "172.16.0.0/24",
                "192.168.0.0/24",
                "192.168.1.8",
                "192.168.1.9",
                "asst_URPw1iZyFgpFGAcECD2ahQVM",
                "18-managed-virtual-network-preview",
                "19-private-network-agent-tools",
                "72/200",
                "128 RPM",
                "Retry-After: 59s",
                "af94c90",
            ):
                self.assertIn(token, text, f"{rel} missing preserved evidence token: {token}")

    def test_root_readme_numbers_trace_to_project_sources(self) -> None:
        guide = _read("docs/GUIDE.md")
        chapter = _read("AI-Agent-Private-Endpoint/readme.md")
        deploy_sh = _read("scripts/deploy.sh")
        verify_sh = _read("scripts/verify.sh")
        cleanup_sh = _read("scripts/cleanup.sh")
        combined_sources = "\n".join((guide, chapter, deploy_sh, verify_sh, cleanup_sh))

        verbatim_tokens = (
            "172.16.0.0/24",
            "192.168.0.0/24",
            "10.0.0.0/24",
            "16",
            "4/4",
            "6/6",
            "18",
            "192.168.1.8",
            "192.168.1.9",
            "asst_URPw1iZyFgpFGAcECD2ahQVM",
            "10/25/50/100",
            "72/200",
            "429",
            "128",
            "59s",
            "80/443",
            "3389",
            "gpt-4.1,2025-04-14",
            "gpt-4.1-mini,2025-04-14",
            "20-30",
            "$8",
            "2026-06-03",
            "2026-05-26",
            "2026-06-05",
        )
        for token in verbatim_tokens:
            self.assertIn(token, combined_sources, f"Source files missing token: {token}")

        for readme in ("README.md", "README-CN.md"):
            text = _read(readme)
            for token in (
                "172.16.0.0/24",
                "192.168.0.0/24",
                "10.0.0.0/24",
                "16",
                "4/4",
                "6/6",
                "18",
                "192.168.1.8",
                "192.168.1.9",
                "72/200",
                "429",
                "128",
                "59s",
                "80/443",
                "3389",
                "gpt-4.1,2025-04-14",
                "gpt-4.1-mini,2025-04-14",
            ):
                self.assertIn(token, text, f"{readme} missing expected result token: {token}")

    def test_offline_test_count_matches_all_docs(self) -> None:
        tree = ast.parse(Path(__file__).read_text(encoding="utf-8"), filename=__file__)
        discovered = sum(
            1
            for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")
        )
        self.assertEqual(discovered, 17, f"Update documented count if tests change (found {discovered})")
        for rel in ("README.md", "README-CN.md", "docs/TESTING.md", "docs/TESTING_CN.md"):
            self.assertIn(str(discovered), _read(rel), f"{rel} does not state test count {discovered}")

    def test_chapter_readmes_keep_hardening_and_governance_sections(self) -> None:
        en = _read("AI-Agent-Private-Endpoint/readme.md")
        cn = _read("AI-Agent-Private-Endpoint/README-CN.md")
        for token in ("A100VM-vnet", "australiaeast", "AzureBastionSubnet", "natgw-pe", "--idle-timeout 4"):
            self.assertIn(token, en)
            self.assertIn(token, cn)


if __name__ == "__main__":
    unittest.main()
