"""Repository-level offline tests for Thermal 3D Modeling Studio.

Standard library only: no Azure sign-in, no network, no CadQuery/FastAPI install, no cost.

    python -m unittest discover -s tests -v

They verify Python syntax across studio/, tools/ and tests/, the static CadQuery AST allow-list on the saved and the
reference scripts, Chinese/English script parity, the 20 scenarios with their 40 saved scenes and 40 saved CadQuery
scripts, the Bicep/PowerShell/three.js deployment configuration, and parity between the counts reported in
README.md / README_CN.md / docs/TESTING*.md and the repository files.
"""
from __future__ import annotations

import ast
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STUDIO = ROOT / "studio"
TOOLS = ROOT / "tools"
INFRA = ROOT / "infra"
DOCS = ROOT / "docs"

for _p in (str(STUDIO), str(TOOLS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cad_i18n  # noqa: E402
import cad_runner  # noqa: E402
import scenarios  # noqa: E402
import vendor_three  # noqa: E402


def _iter_python_files(base: Path) -> list[Path]:
    skip = {".venv", "venv", "__pycache__", ".git"}
    out: list[Path] = []
    for path in sorted(base.rglob("*.py")):
        if any(part in skip for part in path.parts):
            continue
        out.append(path)
    return out


def _read_dict_literal(py_path: Path, name: str) -> dict:
    tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == name:
                    val = ast.literal_eval(node.value)
                    if isinstance(val, dict):
                        return val
    raise AssertionError(f"{py_path} has no literal dict assignment {name} = {{...}}")


class PythonSyntaxAndAllowListTests(unittest.TestCase):
    def test_all_python_files_parse_cleanly(self):
        py_files = _iter_python_files(STUDIO) + _iter_python_files(TOOLS) + _iter_python_files(ROOT / "tests")
        self.assertGreaterEqual(len(py_files), 49)
        for path in py_files:
            with self.subTest(path=str(path.relative_to(ROOT))):
                ast.parse(path.read_text(encoding="utf-8"), filename=str(path))

    def test_reference_cad_scripts_pass_static_allow_list(self):
        zh_scripts = sorted((STUDIO / "cad_examples").glob("*.py"))
        en_scripts = sorted((STUDIO / "cad_examples_en").glob("*.py"))
        self.assertEqual(len(zh_scripts), 16)
        self.assertEqual(len(en_scripts), 16)
        for path in zh_scripts + en_scripts:
            with self.subTest(script=str(path.relative_to(ROOT))):
                err = cad_runner.validate_code(path.read_text(encoding="utf-8"))
                self.assertIsNone(err, f"{path.name} failed cad_runner.validate_code: {err}")

    def test_allow_list_rejects_forbidden_constructs_and_extracts_code(self):
        valid = "import cadquery as cq\nresult = cq.Workplane('XY').box(10, 10, 10)\n"
        self.assertIsNone(cad_runner.validate_code(valid))
        for bad, needle in [
            ("import os\n" + valid, "os"),
            (valid + "open('x', 'w')\n", "open"),
            (valid + "exec('1')\n", "exec"),
            (valid + "cq.exporters.export(result, 'a.step')\n", "export"),
            (valid + "x = result.__class__\n", "__class__"),
            ("result = 1\n", "cadquery"),
            ("import cadquery as cq\nshape = 1\n", "result"),
        ]:
            err = cad_runner.validate_code(bad)
            self.assertIsNotNone(err)
            self.assertIn(needle, err)
        wrapped = f"<<<SUMMARY>>>\nok\n<<<CAD>>>\n{valid}<<<END>>>"
        self.assertEqual(cad_runner.extract_code(wrapped).strip(), valid.strip())
        fenced = f"note\n```python\n{valid}```\n"
        self.assertEqual(cad_runner.extract_code(fenced).strip(), valid.strip())

    def test_english_cad_scripts_have_no_chinese_leftovers(self):
        for path in sorted((STUDIO / "cad_examples_en").glob("*.py")):
            with self.subTest(script=path.name):
                self.assertEqual(cad_i18n.fragments(path.read_text(encoding="utf-8")), [])
        for name in ("fragments.json", "i18n_en.json"):
            data = json.loads((STUDIO / "cad_examples_en" / name).read_text(encoding="utf-8"))
            self.assertIsInstance(data, dict)
            self.assertGreater(len(data), 0)


class ScenarioAndCacheParityTests(unittest.TestCase):
    def test_twenty_scenarios_across_three_industry_groups(self):
        self.assertEqual(len(scenarios.SCENARIOS), 20)
        self.assertEqual(set(scenarios.INDUSTRIES.keys()), {"thermal", "notebook", "general"})
        ids = [s["id"] for s in scenarios.SCENARIOS]
        self.assertEqual(len(ids), len(set(ids)))

    def test_forty_saved_scenes_match_scenarios_and_schema(self):
        cache_dir = STUDIO / "cache"
        cache_files = sorted(cache_dir.glob("*.json"))
        self.assertEqual(len(cache_files), 40)
        ids = {s["id"] for s in scenarios.SCENARIOS}
        expected_names = {f"{sid}.json" for sid in ids} | {f"{sid}.en.json" for sid in ids}
        self.assertEqual({p.name for p in cache_files}, expected_names)
        required = {"scenario_id", "model", "ok", "html", "metrics", "summary", "suggestions"}
        for path in cache_files:
            with self.subTest(cache=path.name):
                doc = json.loads(path.read_text(encoding="utf-8"))
                self.assertTrue(required <= set(doc.keys()))
                self.assertTrue(doc["ok"])
                self.assertEqual(doc["model"], "gpt-6.3-astra")
                self.assertIn(doc["scenario_id"], ids)
        # ... and the page names that model where it speaks of the saved examples
        self.assertIn(r".replace(/\{EXAMPLES_MODEL\}/g, 'GPT-6.3')", (STUDIO / "static" / "app.js").read_text(encoding="utf-8"))

    def test_every_scenario_has_the_script_the_model_wrote_in_both_languages(self):
        ids = {s["id"] for s in scenarios.SCENARIOS}
        for folder in ("cad_saved", "cad_saved_en"):
            scripts = sorted((STUDIO / folder).glob("*.py"))
            self.assertEqual({p.stem for p in scripts}, ids)
            self.assertEqual({p.stem for p in (STUDIO / folder).glob("*.json")}, ids)
            for path in scripts:
                with self.subTest(script=str(path.relative_to(ROOT))):
                    code, record = path.read_text(encoding="utf-8"), json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
                    self.assertIsNone(cad_runner.validate_code(code))
                    self.assertTrue(record["summary"])
                    if folder.endswith("_en"):
                        self.assertEqual(cad_i18n.fragments(code), [])
                    else:
                        self.assertEqual(record["actual_model"], "gpt-6.3-astra-2026-12-11")

    def test_reference_cad_script_ids_and_key_dimensions(self):
        ids = {s["id"] for s in scenarios.SCENARIOS}
        references = {p.stem for p in (STUDIO / "cad_examples").glob("*.py")}
        self.assertLessEqual(references, ids)
        self.assertEqual({p.stem for p in (STUDIO / "cad_examples_en").glob("*.py")}, references)

        coldplate_p = _read_dict_literal(STUDIO / "cad_examples" / "coldplate.py", "P")
        self.assertEqual(
            (coldplate_p["plateLength"], coldplate_p["plateWidth"], coldplate_p["plateThickness"], coldplate_p["channelRuns"]),
            (320, 180, 12, 6),
        )
        module_p = _read_dict_literal(STUDIO / "cad_examples" / "module.py", "P")
        self.assertEqual(module_p["plateN"], 20)

        fixture_parts = json.loads(
            (STUDIO / "tests" / "fixtures" / "cad_reference_coldplate" / "parts.json").read_text(encoding="utf-8")
        )
        self.assertEqual(len(fixture_parts), 4)


class InfraAndConfigTests(unittest.TestCase):
    def test_bicep_template_enforces_entra_only_models_and_security(self):
        bicep = (INFRA / "main.bicep").read_text(encoding="utf-8")
        for needle in (
            "disableLocalAuth: true",
            "param gptModel string = 'gpt-6.3-astra'",
            "param gptModelVersion string = '2026-12-11'",
            "param imageModelName string = 'gpt-image-2.5-sunburst'",
            "param imageModelVersion string = '2026-09-08'",
            "5e0bd9bd-7b93-4f28-af87-19fc36ad61bd",
            "securityType: 'TrustedLaunch'",
            "destinationPortRange: '443'",
            "destinationPortRange: '80'",
        ):
            self.assertIn(needle, bicep)
        hosted = (INFRA / "hosted.bicep").read_text(encoding="utf-8")
        for needle in (
            "disableLocalAuth: true",
            "adminUserEnabled: false",
            "allowInsecure: false",
            "7f951dda-4ed3-4680-a7ca-43fe172d538d",  # AcrPull: the agent and the web front pull images by identity
            "eed3b665-ab3a-47b6-8f48-c9382fb1dad6",  # Foundry Agent Consumer: the web front calls the agent
            "5e0bd9bd-7b93-4f28-af87-19fc36ad61bd",  # Cognitive Services OpenAI User: the agent calls the models
            "@secure()",
            "param gptModel string = 'gpt-6.3-astra'",
            "param gptModelVersion string = '2026-12-11'",
        ):
            self.assertIn(needle, hosted)

    def test_deployment_scripts_and_defaults_exist(self):
        for rel in ("up.ps1", "verify.ps1", "down.ps1", "vm-install.sh",
                    "hosted.bicep", "up-hosted.ps1", "deploy_agent.py", "requirements-deploy.txt"):
            path = INFRA / rel
            self.assertTrue(path.is_file(), rel)
            self.assertGreater(path.stat().st_size, 0, rel)
        deploy_reqs = (INFRA / "requirements-deploy.txt").read_text(encoding="utf-8")
        for pin in ("azure-ai-projects==2.11.0", "azure-identity==1.27.1"):
            self.assertIn(pin, deploy_reqs)
        up = (INFRA / "up.ps1").read_text(encoding="utf-8")
        self.assertIn("[int]$Gpt6Capacity = 100", up)
        self.assertIn("[int]$ImageCapacity = 2", up)
        self.assertIn("gpt-image-2.5-sunburst", up)
        self.assertIn("THERMAL_INSTALL=PASS", up)
        for script in (up, (INFRA / "up-hosted.ps1").read_text(encoding="utf-8")):
            self.assertIn("[string]$GptModel = 'gpt-6.3-astra'", script)
            self.assertIn("[string]$GptModelVersion = '2026-12-11'", script)

    def test_env_example_and_pinned_constraints(self):
        env_example = (STUDIO / ".env.example").read_text(encoding="utf-8")
        self.assertIn("AOAI_DEPLOYMENT=gpt-6.3-astra", env_example)
        self.assertIn("SELF_CHECK=1", env_example)
        self.assertIn("AOAI_REASONING_EFFORT=low", env_example)
        self.assertIn("HOST_CONNECTION_FOR_ALL=1", env_example)
        constraints = (STUDIO / "deploy" / "constraints.txt").read_text(encoding="utf-8")
        for pin in ("cadquery==2.8.0", "cadquery-ocp==7.9.3.1.1", "fastapi==0.141.1"):
            self.assertIn(pin, constraints)

    def test_threejs_vendor_manifest_and_shell_script_match(self):
        self.assertEqual(vendor_three.VERSION, "0.160.0")
        self.assertEqual(len(vendor_three.FILES), 15)
        for pkg_path, (rel_path, digest) in vendor_three.FILES.items():
            self.assertRegex(digest, r"^[0-9a-f]{64}$", pkg_path)
            self.assertTrue(rel_path.endswith(".js"), rel_path)
        sh = (STUDIO / "deploy" / "vendor_three.sh").read_text(encoding="utf-8")
        for pkg_path in vendor_three.FILES:
            self.assertIn(pkg_path, sh)


class StudioTestsAndDocsParityTests(unittest.TestCase):
    def test_studio_unit_and_node_test_counts_match_documentation(self):
        py_counts = {}
        for path in sorted((STUDIO / "tests").glob("test_*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            py_counts[path.name] = sum(
                1
                for n in ast.walk(tree)
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test_")
            )
        self.assertEqual(py_counts, {"test_cad.py": 37, "test_generation.py": 58, "test_proposal.py": 9})
        self.assertEqual(sum(py_counts.values()), 104)

        cjs_counts = {}
        for path in sorted((STUDIO / "tests").glob("*.cjs")):
            cjs_counts[path.name] = len(re.findall(r"\btest\s*\(", path.read_text(encoding="utf-8")))
        self.assertEqual(cjs_counts, {"test_connection.cjs": 17, "test_viewer_bridge.cjs": 26})
        self.assertEqual(sum(cjs_counts.values()), 43)

    def test_docs_twins_and_readme_backlinks(self):
        md_files = sorted(p.name for p in DOCS.glob("*.md"))
        self.assertIn("TESTING.md", md_files)
        self.assertIn("TESTING_CN.md", md_files)
        for name in md_files:
            twin = re.sub(r"_CN\.md$", ".md", name) if name.endswith("_CN.md") else name[:-3] + "_CN.md"
            self.assertIn(twin, md_files, f"missing language twin for {name}")
            text = (DOCS / name).read_text(encoding="utf-8")
            self.assertRegex(text, r"\]\(\.\./README(_CN)?\.md\)")

    def test_readme_pair_reports_verified_project_counts(self):
        for name in ("README.md", "README_CN.md"):
            text = (ROOT / name).read_text(encoding="utf-8")
            for num in ("20", "40", "16", "320", "180", "12", "104", "43"):
                self.assertRegex(text, rf"(?<!\d){num}(?!\d)", f"{name} missing verified count {num}")


if __name__ == "__main__":
    unittest.main()
