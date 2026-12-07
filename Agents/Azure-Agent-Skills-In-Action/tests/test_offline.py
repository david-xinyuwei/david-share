"""Offline unit tests for Agents/Azure-Agent-Skills-In-Action.

Runs with the Python standard library only (no Azure sign-in, no network,
no third-party packages). Covers Python syntax, skill and JSON/CSV/binary
artifact integrity, redaction boundaries, and README evidence parity.
"""

from __future__ import annotations

import ast
import collections
import csv
import datetime
import json
import pathlib
import re
import unittest
import wave

ROOT = pathlib.Path(__file__).resolve().parent.parent
EVAL_DIR = ROOT / "evaluation"
RESULTS_DIR = EVAL_DIR / "results"
SKILL_DEMOS = ROOT / "skill-demos"
IMAGES_DIR = ROOT / "images"
SLIDES_DIR = ROOT / "slides"
SCRIPTS_DIR = ROOT / "scripts"

LFS_PREFIX = b"version https://git-lfs.github.com/spec/v1"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
GUID_RE = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
)
# Public Azure built-in RoleDefinition GUID present in role_assignment_list output
ALLOWED_BUILTIN_ROLE_GUIDS = {
    "25fbc0a9-bd7c-42a3-aa1a-3b75d497ee68",
}


def is_lfs_pointer(path: pathlib.Path) -> bool:
    return path.read_bytes()[: len(LFS_PREFIX)] == LFS_PREFIX


class TestPythonSyntax(unittest.TestCase):
    def test_all_python_files_parse(self):
        py_files = sorted(ROOT.rglob("*.py"))
        self.assertGreaterEqual(len(py_files), 18, "expected at least 18 Python files in project")
        for py_file in py_files:
            rel = py_file.relative_to(ROOT).as_posix()
            source = py_file.read_text(encoding="utf-8-sig")
            tree = ast.parse(source, filename=rel)
            self.assertIsInstance(tree, ast.Module, msg=f"failed AST check for {rel}")

    def test_mcp_builder_server_defines_five_readonly_tools(self):
        server_path = SKILL_DEMOS / "mcp-builder" / "evaluation_mcp_server.py"
        tree = ast.parse(server_path.read_text(encoding="utf-8-sig"), filename=server_path.name)

        expected_tools = {
            "eval_summary",
            "eval_tool_result",
            "eval_list_tools",
            "eval_family_breakdown",
            "eval_blockers",
        }
        found_readonly = set()
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name in expected_tools:
                for dec in node.decorator_list:
                    if isinstance(dec, ast.Call):
                        for kw in dec.keywords:
                            if kw.arg == "annotations":
                                ann = ast.literal_eval(kw.value)
                                if ann.get("readOnlyHint") is True:
                                    found_readonly.add(node.name)
        self.assertEqual(found_readonly, expected_tools)

        # Verify embedded fallback summary matches the recorded JSON evaluation summary
        eval_data = json.loads((RESULTS_DIR / "full_value_evaluation.json").read_text(encoding="utf-8-sig"))
        source = server_path.read_text(encoding="utf-8-sig")
        for status, count in eval_data["summary"].items():
            self.assertIn(f'"{status}": {count}', source)

    def test_pydantic_demo_defines_multi_model_classes(self):
        demo_path = SKILL_DEMOS / "sdk-python" / "07_pydantic_models.py"
        tree = ast.parse(demo_path.read_text(encoding="utf-8-sig"), filename=demo_path.name)
        class_names = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}
        self.assertTrue({"AgentBase", "AgentCreate", "AgentUpdate", "AgentResponse"} <= class_names)
        source = demo_path.read_text(encoding="utf-8-sig")
        self.assertIn("@field_validator", source)


class TestDataAndSkillArtifacts(unittest.TestCase):
    def test_all_json_files_valid_or_lfs(self):
        json_files = sorted(ROOT.rglob("*.json"))
        self.assertGreaterEqual(len(json_files), 5)
        for jf in json_files:
            if is_lfs_pointer(jf):
                continue
            parsed = json.loads(jf.read_text(encoding="utf-8-sig"))
            self.assertIsInstance(parsed, (dict, list), msg=jf.as_posix())

    def test_skill_creator_frontmatter_and_sections(self):
        skill_path = SKILL_DEMOS / "skill-creator" / "azure-mcp-evaluation-SKILL.md"
        text = skill_path.read_text(encoding="utf-8-sig")
        self.assertTrue(text.startswith("---\n"), "SKILL.md must start with YAML frontmatter")
        parts = text.split("---\n", 2)
        self.assertGreaterEqual(len(parts), 3, "SKILL.md frontmatter must be closed with ---")
        frontmatter = parts[1]
        self.assertIn("name: azure-mcp-evaluation", frontmatter)
        self.assertIn("description:", frontmatter)
        self.assertIn("USE FOR:", frontmatter)
        self.assertIn("DO NOT USE FOR:", frontmatter)
        self.assertIn("compatibility:", frontmatter)
        for heading in ("## Tool Classification Rules", "## Calling Convention", "## Safety Rules"):
            self.assertIn(heading, parts[2])

    def test_foundry_source_deploy_metadata(self):
        meta_path = SKILL_DEMOS / "foundry-source-deploy" / "agent-code" / "metadata.json"
        meta = json.loads(meta_path.read_text(encoding="utf-8-sig"))
        definition = meta["definition"]
        self.assertEqual(definition["kind"], "hosted")
        self.assertEqual(definition["code_configuration"]["runtime"], "python_3_13")
        self.assertEqual(definition["code_configuration"]["dependency_resolution"], "remote_build")
        self.assertEqual(definition["code_configuration"]["entry_point"], ["python", "main.py"])

    def test_podcast_audio_and_transcript(self):
        wav_path = SKILL_DEMOS / "podcast-generation" / "evaluation-podcast.wav"
        self.assertTrue(wav_path.is_file())
        if not is_lfs_pointer(wav_path):
            with wave.open(str(wav_path), "rb") as wf:
                self.assertEqual(wf.getnchannels(), 1)
                self.assertEqual(wf.getsampwidth(), 2)
                self.assertEqual(wf.getframerate(), 24000)
                duration_s = wf.getnframes() / wf.getframerate()
                self.assertAlmostEqual(duration_s, 126.0, delta=3.0)
        transcript = (SKILL_DEMOS / "podcast-generation" / "evaluation-podcast-transcript.txt").read_text(
            encoding="utf-8-sig"
        )
        turns = [line for line in transcript.splitlines() if line.startswith(("[Alex]:", "[Sam]:"))]
        self.assertEqual(len(turns), 10)

    def test_slide_previews_and_diagrams_present(self):
        previews = [SLIDES_DIR / "preview" / f"slide-{i:02d}.png" for i in range(1, 15)]
        diagrams = [
            IMAGES_DIR / "architecture-overview.png",
            IMAGES_DIR / "skills-ecosystem-map.png",
            IMAGES_DIR / "apm-lifecycle.png",
            IMAGES_DIR / "deploy-workflow.png",
            IMAGES_DIR / "platform-stickiness.png",
        ]
        for img in previews + diagrams:
            self.assertTrue(img.is_file(), msg=f"missing image {img}")
            if not is_lfs_pointer(img):
                self.assertTrue(img.read_bytes().startswith(PNG_MAGIC), msg=f"not a PNG: {img}")

    def test_full_value_csv_schema(self):
        csv_path = RESULTS_DIR / "full_value_matrix.csv"
        with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            self.assertEqual(
                reader.fieldnames,
                [
                    "tool",
                    "family",
                    "mode",
                    "command",
                    "finalStatus",
                    "runtimeStatus",
                    "durationMs",
                    "outputLength",
                    "missingRequired",
                ],
            )
            rows = list(reader)
        self.assertEqual(len(rows), 63)
        self.assertEqual(len({r["tool"] for r in rows}), 63)


class TestRedactionBoundary(unittest.TestCase):
    def test_evaluation_outputs_contain_no_unredacted_guids(self):
        saw_placeholder = False
        for path in sorted(EVAL_DIR.rglob("*")):
            if not path.is_file():
                continue
            text = path.read_text(encoding="utf-8-sig", errors="replace")
            if "YOUR-SUBSCRIPTION-ID" in text or "<redacted-guid>" in text:
                saw_placeholder = True
            # No live subscription or tenant GUIDs may appear in evaluation logs/results
            self.assertIsNone(
                re.search(r"/subscriptions/[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-", text),
                msg=f"unredacted subscription path in {path.relative_to(ROOT)}",
            )
            self.assertIsNone(
                re.search(r'"(?:subscriptionId|tenantId)"\s*:\s*"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-', text),
                msg=f"unredacted subscriptionId/tenantId in {path.relative_to(ROOT)}",
            )
            unknown_guids = set(GUID_RE.findall(text)) - ALLOWED_BUILTIN_ROLE_GUIDS
            self.assertEqual(
                unknown_guids,
                set(),
                msg=f"unexpected GUIDs in {path.relative_to(ROOT)}: {sorted(unknown_guids)}",
            )
        self.assertTrue(saw_placeholder, "expected redaction placeholders in evaluation outputs")

    def test_root_readmes_contain_no_guids_or_old_subscription_prefixes(self):
        for name in ("README.md", "README-CN.md"):
            text = (ROOT / name).read_text(encoding="utf-8-sig")
            self.assertEqual(GUID_RE.findall(text), [], msg=f"raw GUID found in {name}")
            for old_prefix in ("08f95cfd", "9812d5f8"):
                self.assertNotIn(old_prefix, text, msg=f"old subscription/tenant prefix in {name}")

    def test_scripts_contain_no_live_subscription_guids(self):
        js_files = sorted(SCRIPTS_DIR.glob("*.js"))
        self.assertGreaterEqual(len(js_files), 10)
        for js in js_files:
            text = js.read_text(encoding="utf-8-sig")
            self.assertEqual(GUID_RE.findall(text), [], msg=f"raw GUID in {js.relative_to(ROOT)}")


class TestEvidenceParity(unittest.TestCase):
    def test_mcp_63_tool_summary_matches_records_and_csv(self):
        data = json.loads((RESULTS_DIR / "full_value_evaluation.json").read_text(encoding="utf-8-sig"))
        expected = {
            "EXECUTED": 45,
            "SCHEMA_VERIFIED": 9,
            "TOOL_ERROR": 5,
            "BLOCKED_UNSAFE": 2,
            "FAILED": 2,
        }
        self.assertEqual(data["summary"], expected)
        self.assertEqual(len(data["records"]), 63)

        record_counts = collections.Counter(r["finalStatus"] for r in data["records"])
        self.assertEqual(dict(record_counts), expected)

        with (RESULTS_DIR / "full_value_matrix.csv").open("r", encoding="utf-8-sig", newline="") as fh:
            csv_counts = collections.Counter(r["finalStatus"] for r in csv.DictReader(fh))
        self.assertEqual(dict(csv_counts), expected)

        summary_md = (RESULTS_DIR / "full_value_summary.md").read_text(encoding="utf-8-sig")
        for status, count in expected.items():
            self.assertIn(f"| {status} | {count} |", summary_md)

    def test_mcp_run_timestamp_and_duration(self):
        data = json.loads((RESULTS_DIR / "full_value_evaluation.json").read_text(encoding="utf-8-sig"))
        start = datetime.datetime.fromisoformat(data["startedAt"].replace("Z", "+00:00"))
        end = datetime.datetime.fromisoformat(data["finishedAt"].replace("Z", "+00:00"))
        self.assertEqual(start.date().isoformat(), "2026-05-12")
        elapsed = (end - start).total_seconds()
        self.assertEqual(round(elapsed), 64)

    def test_representative_tool_metrics_match_readmes(self):
        with (RESULTS_DIR / "full_value_matrix.csv").open("r", encoding="utf-8-sig", newline="") as fh:
            by_tool = {r["tool"]: r for r in csv.DictReader(fh)}

        readme_en = (ROOT / "README.md").read_text(encoding="utf-8-sig")
        readme_cn = (ROOT / "README-CN.md").read_text(encoding="utf-8-sig")

        checked_tools = [
            "role",
            "quota",
            "azureterraform",
            "bicepschema",
            "policy",
            "group_list",
            "pricing",
            "advisor",
            "compute",
            "extension_cli_generate",
            "subscription_list",
            "functions",
        ]
        for tool in checked_tools:
            row = by_tool[tool]
            self.assertEqual(row["finalStatus"], "EXECUTED")
            dur = row["durationMs"]
            dur_comma = f"{int(dur):,}"
            out_len = row["outputLength"]
            out_comma = f"{int(out_len):,}"
            for label, page in (("README.md", readme_en), ("README-CN.md", readme_cn)):
                self.assertIn(tool, page, msg=f"{tool} missing in {label}")
                self.assertTrue(
                    dur in page or dur_comma in page,
                    msg=f"{tool} duration {dur} ms missing in {label}",
                )
                self.assertTrue(
                    out_len in page or out_comma in page,
                    msg=f"{tool} output length {out_len} missing in {label}",
                )

    def test_skill_demo_deliverable_counts(self):
        review = (SKILL_DEMOS / "frontend-design-review" / "review-report.md").read_text(encoding="utf-8-sig")
        for token in ("726", "5.7/10", "4/10", "2/10"):
            self.assertIn(token, review)

        issues = (SKILL_DEMOS / "github-issue-creator" / "generated-issues.md").read_text(encoding="utf-8-sig")
        self.assertEqual(len(re.findall(r"^### Generated Issue #\d+", issues, re.M)), 3)

        kql = (SKILL_DEMOS / "kql" / "agent-monitoring.kql").read_text(encoding="utf-8-sig")
        self.assertEqual(len(re.findall(r"^// Q\d+\.", kql, re.M)), 7)

        learnings = (SKILL_DEMOS / "continual-learning" / "learnings.md").read_text(encoding="utf-8-sig")
        self.assertEqual(len(re.findall(r"^- \*\*2026-05-12\*\*", learnings, re.M)), 16)

        for sdk_dir in ("sdk-python", "sdk-dotnet", "sdk-typescript", "sdk-java", "sdk-rust"):
            self.assertTrue((SKILL_DEMOS / sdk_dir).is_dir(), msg=f"missing {sdk_dir}")

    def test_readme_and_cn_report_canonical_counts_and_docs_links(self):
        en = (ROOT / "README.md").read_text(encoding="utf-8-sig")
        cn = (ROOT / "README-CN.md").read_text(encoding="utf-8-sig")
        for num in ("63", "45", "61", "14", "26", "174", "193", "64"):
            self.assertIn(num, en, msg=f"{num} missing in README.md")
            self.assertIn(num, cn, msg=f"{num} missing in README-CN.md")
        self.assertIn("docs/RESULTS.md", en)
        self.assertIn("docs/TESTING.md", en)
        self.assertIn("docs/RESULTS_CN.md", cn)
        self.assertIn("docs/TESTING_CN.md", cn)

    def test_evaluation_script_safety_lists_present(self):
        script = (SCRIPTS_DIR / "run_full_value_evaluation.js").read_text(encoding="utf-8-sig")
        for word in ("'create'", "'delete'", "'send'", "'migrate'", "'purge'"):
            self.assertIn(word, script)
        for word in ("'list'", "'get'", "'show'", "'query'"):
            self.assertIn(word, script)


if __name__ == "__main__":
    unittest.main()
