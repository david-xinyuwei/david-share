"""Offline unit tests for Multimodal-Models/MedImageParse.

Uses only the Python standard library (no Azure calls, network access, GPU,
Streamlit runtime, PyTorch, NumPy, or nibabel imports).
"""

from __future__ import annotations

import ast
import hashlib
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHAPTER = ROOT / "BiomedParse-Fine-Tuning"
DOCS = ROOT / "docs"
INFRA = ROOT / "infra"
TEST_IMAGES = ROOT / "test_images"

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import user_auth  # noqa: E402


def _parse_module(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def _load_pure_function(path: Path, func_name: str):
    tree = _parse_module(path)
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == func_name:
            mod = ast.Module(body=[node], type_ignores=[])
            ast.fix_missing_locations(mod)
            ns: dict = {}
            exec(compile(mod, str(path), "exec"), ns)
            return ns[func_name]
    raise AssertionError(f"Function {func_name} not found in {path}")


class TestPythonSyntax(unittest.TestCase):
    """All project Python modules parse cleanly with ast.parse."""

    PY_FILES = [
        ROOT / "app_clean.py",
        ROOT / "user_auth.py",
        CHAPTER / "finetune_2d.py",
        CHAPTER / "finetune_3d.py",
        CHAPTER / "visualize_2d.py",
        CHAPTER / "visualize_3d.py",
    ]

    def test_all_python_files_parse(self) -> None:
        for path in self.PY_FILES:
            with self.subTest(file=str(path.relative_to(ROOT))):
                self.assertTrue(path.is_file(), f"Missing {path}")
                tree = _parse_module(path)
                self.assertIsInstance(tree, ast.Module)

    def test_user_manager_methods_present(self) -> None:
        tree = _parse_module(ROOT / "user_auth.py")
        cls = next(
            n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "UserManager"
        )
        methods = {n.name for n in cls.body if isinstance(n, ast.FunctionDef)}
        expected = {
            "__init__",
            "_load_users",
            "_create_default_users",
            "_save_users",
            "_hash_password",
            "authenticate",
            "change_password",
            "add_user",
            "delete_user",
            "get_user_config",
            "save_user_config",
            "is_admin",
            "list_users",
        }
        self.assertEqual(methods, expected)


class TestUserManager(unittest.TestCase):
    """Behavior of user_auth.UserManager against an isolated temp file."""

    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self._orig_users_file = user_auth.USERS_FILE
        user_auth.USERS_FILE = Path(self._tmpdir.name) / ".medimageparse_users.json"

    def tearDown(self) -> None:
        user_auth.USERS_FILE = self._orig_users_file
        self._tmpdir.cleanup()

    def test_default_admin_created_with_sha256_hash(self) -> None:
        mgr = user_auth.UserManager()
        self.assertTrue(user_auth.USERS_FILE.is_file())
        self.assertIn("admin", mgr.users)
        expected_hash = hashlib.sha256(b"admin123").hexdigest()
        self.assertEqual(mgr.users["admin"]["password_hash"], expected_hash)
        self.assertTrue(mgr.is_admin("admin"))
        self.assertEqual(mgr.get_user_config("admin")["model_type"], "MedImageParse (2D)")

    def test_authenticate_valid_invalid_and_missing(self) -> None:
        mgr = user_auth.UserManager()
        self.assertTrue(mgr.authenticate("admin", "admin123"))
        self.assertFalse(mgr.authenticate("admin", "wrongpass"))
        self.assertFalse(mgr.authenticate("nobody", "admin123"))

    def test_add_user_validation_and_persistence(self) -> None:
        mgr = user_auth.UserManager()
        ok, _ = mgr.add_user("ab", "secret123")
        self.assertFalse(ok)
        ok, _ = mgr.add_user("doctor1", "12345")
        self.assertFalse(ok)
        ok, _ = mgr.add_user("doctor1", "secret123", role="user")
        self.assertTrue(ok)
        ok, _ = mgr.add_user("doctor1", "secret123")
        self.assertFalse(ok)

        reloaded = user_auth.UserManager()
        self.assertTrue(reloaded.authenticate("doctor1", "secret123"))
        self.assertFalse(reloaded.is_admin("doctor1"))

    def test_change_password_validation_and_persistence(self) -> None:
        mgr = user_auth.UserManager()
        ok, _ = mgr.change_password("admin", "badold", "newpass123")
        self.assertFalse(ok)
        ok, _ = mgr.change_password("admin", "admin123", "short")
        self.assertFalse(ok)
        ok, _ = mgr.change_password("admin", "admin123", "newpass123")
        self.assertTrue(ok)

        reloaded = user_auth.UserManager()
        self.assertFalse(reloaded.authenticate("admin", "admin123"))
        self.assertTrue(reloaded.authenticate("admin", "newpass123"))

    def test_delete_user_protects_admin_and_removes_others(self) -> None:
        mgr = user_auth.UserManager()
        ok, _ = mgr.delete_user("admin")
        self.assertFalse(ok)
        ok, _ = mgr.delete_user("missing_user")
        self.assertFalse(ok)

        mgr.add_user("clinician", "pass1234")
        ok, _ = mgr.delete_user("clinician")
        self.assertTrue(ok)
        usernames = [u["username"] for u in mgr.list_users()]
        self.assertEqual(usernames, ["admin"])

    def test_user_config_roundtrip(self) -> None:
        mgr = user_auth.UserManager()
        cfg = {
            "endpoint_url": "https://example.swedencentral.inference.ml.azure.com/score",
            "api_key": "dummy-key",
            "model_type": "MedImageParse 3D",
        }
        self.assertTrue(mgr.save_user_config("admin", cfg))
        self.assertFalse(mgr.save_user_config("unknown", cfg))
        self.assertEqual(mgr.get_user_config("unknown"), {})

        reloaded = user_auth.UserManager()
        self.assertEqual(reloaded.get_user_config("admin"), cfg)

    def test_corrupted_users_file_falls_back_to_default(self) -> None:
        user_auth.USERS_FILE.write_text("{not valid json", encoding="utf-8")
        mgr = user_auth.UserManager()
        self.assertTrue(mgr.authenticate("admin", "admin123"))


class TestAppCleanStaticContracts(unittest.TestCase):
    """Static AST and constant checks for app_clean.py (no Streamlit runtime)."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.source = (ROOT / "app_clean.py").read_text(encoding="utf-8")
        cls.tree = ast.parse(cls.source, filename="app_clean.py")

    def test_expected_functions_defined(self) -> None:
        funcs = {n.name for n in self.tree.body if isinstance(n, ast.FunctionDef)}
        expected = {
            "show_login_page",
            "check_authentication",
            "show_account_settings",
            "load_user_config",
            "save_user_config",
            "decode_base64_to_nifti",
            "plot_3d_slices",
        }
        self.assertTrue(expected.issubset(funcs), f"Missing: {expected - funcs}")

    def test_model_configs_and_env_vars(self) -> None:
        for token in (
            "MedImageParse (2D)",
            "MedImageParse 3D",
            "AI_FOUNDRY_MedImageParse2D_ENDPOINT",
            "AI_FOUNDRY_MedImageParse2D_KEY",
            "AI_FOUNDRY_MedImageParse3D_ENDPOINT",
            "AI_FOUNDRY_MedImageParse3D_KEY",
        ):
            self.assertIn(token, self.source)

    def test_2d_and_3d_protocol_constants(self) -> None:
        self.assertIn("target_size = (1024, 1024)", self.source)
        self.assertIn("timeout=300", self.source)
        self.assertIn("len(nifti_bytes) < 348", self.source)
        self.assertIn("16 biomedical categories", self.source)
        self.assertIn('"columns": ["image", "text"]', self.source)

    def test_default_login_hint_matches_user_auth(self) -> None:
        self.assertIn("admin123", self.source)


class TestInfraAndAssets(unittest.TestCase):
    """Infrastructure files, dependencies, sample images, and docs links."""

    def test_azure_yaml_and_requirements(self) -> None:
        azure_yaml = (ROOT / "azure.yaml").read_text(encoding="utf-8")
        self.assertIn("name: MedImageParse", azure_yaml)
        self.assertIn("host: appservice", azure_yaml)
        self.assertIn("language: python", azure_yaml)

        reqs = [
            line.strip()
            for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        self.assertEqual(
            reqs,
            [
                "streamlit==1.31.0",
                "Pillow==10.2.0",
                "matplotlib==3.8.3",
                "numpy==1.26.4",
                "nibabel==5.2.1",
            ],
        )

    def test_bicep_templates_present_and_consistent(self) -> None:
        params = json.loads((INFRA / "main.parameters.json").read_text(encoding="utf-8"))
        self.assertIn("environmentName", params["parameters"])
        self.assertIn("location", params["parameters"])

        main_bicep = (INFRA / "main.bicep").read_text(encoding="utf-8")
        self.assertIn("targetScope = 'subscription'", main_bicep)
        self.assertIn("./modules/monitor.bicep", main_bicep)
        self.assertIn("./modules/app-service.bicep", main_bicep)

        app_bicep = (INFRA / "modules" / "app-service.bicep").read_text(encoding="utf-8")
        for token in (
            "name: 'B1'",
            "linuxFxVersion: 'PYTHON|3.11'",
            "httpsOnly: true",
            "minTlsVersion: '1.2'",
            "app_clean.py --server.port=8000",
            "healthCheckPath: '/healthz'",
        ):
            self.assertIn(token, app_bicep)

        mon_bicep = (INFRA / "modules" / "monitor.bicep").read_text(encoding="utf-8")
        self.assertIn("retentionInDays: 30", mon_bicep)
        self.assertIn("dailyQuotaGb: 1", mon_bicep)

    def test_sample_images_exist(self) -> None:
        heart = TEST_IMAGES / "heart.png"
        self.assertTrue(heart.is_file())
        self.assertTrue(heart.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))

        nifti = TEST_IMAGES / "chris_t1.nii.gz"
        self.assertTrue(nifti.is_file())
        raw = nifti.read_bytes()
        is_gzip = raw.startswith(b"\x1f\x8b")
        is_lfs = raw.startswith(b"version https://git-lfs.github.com/spec/v1")
        self.assertTrue(is_gzip or is_lfs, "chris_t1.nii.gz is neither gzip nor Git LFS pointer")
        if is_lfs:
            self.assertIn(b"size 4183263", raw)

    def test_docs_bilingual_twins_and_backlinks(self) -> None:
        md_files = sorted(p.name for p in DOCS.glob("*.md"))
        self.assertGreaterEqual(len(md_files), 8)
        for name in md_files:
            twin = re.sub(r"_CN\.md$", ".md", name) if name.endswith("_CN.md") else name[:-3] + "_CN.md"
            self.assertIn(twin, md_files, f"Missing twin {twin} for docs/{name}")
            text = (DOCS / name).read_text(encoding="utf-8")
            self.assertRegex(
                text,
                re.compile(r"\]\(\.\./README(_CN)?\.md\)", re.IGNORECASE),
                f"docs/{name} missing backlink to root README",
            )


class TestBiomedParseChapter(unittest.TestCase):
    """Read-only checks on the merged BiomedParse-Fine-Tuning chapter."""

    def test_chapter_structure_and_comparison_pngs(self) -> None:
        expected_files = [
            "README.md",
            "README-CN.md",
            "requirements.txt",
            "finetune_2d.py",
            "finetune_3d.py",
            "visualize_2d.py",
            "visualize_3d.py",
            "images/biomedparse_2d_comparison.png",
            "images/biomedparse_3d_comparison.png",
        ]
        for rel in expected_files:
            path = CHAPTER / rel
            self.assertTrue(path.is_file(), f"Missing BiomedParse-Fine-Tuning/{rel}")
            if rel.endswith(".png"):
                self.assertTrue(path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))

    def test_get_organ_prompt_from_visualize_2d(self) -> None:
        get_organ_prompt = _load_pure_function(CHAPTER / "visualize_2d.py", "get_organ_prompt")
        self.assertEqual(get_organ_prompt("slice025_left_kidney.png"), "left kidney")
        self.assertEqual(get_organ_prompt("slice025_right_kidney.png"), "right kidney")
        self.assertEqual(get_organ_prompt("slice030_liver.png"), "liver")

    def test_finetune_scripts_hyperparameters(self) -> None:
        for script in ("finetune_2d.py", "finetune_3d.py"):
            tree = _parse_module(CHAPTER / script)
            assigns = {}
            for node in tree.body:
                if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                    try:
                        assigns[node.targets[0].id] = ast.literal_eval(node.value)
                    except ValueError:
                        pass
            self.assertEqual(assigns.get("NUM_EPOCHS"), 100, script)
            self.assertEqual(assigns.get("LEARNING_RATE"), 1e-5, script)
            if script == "finetune_3d.py":
                self.assertEqual(set(assigns["TARGET_ORGANS"].keys()), {11, 12})

    def test_biomedparse_reported_averages_arithmetic(self) -> None:
        # 2D 6 test slices from BiomedParse-Fine-Tuning/README.md
        before_2d = [34.9, 47.6, 41.7, 53.2, 39.8, 37.9]
        after_2d = [97.7, 97.5, 95.9, 92.0, 94.2, 68.7]
        avg_before_2d = round(sum(before_2d) / len(before_2d), 1)
        avg_after_2d = round(sum(after_2d) / len(after_2d), 1)
        self.assertEqual(avg_before_2d, 42.5)
        self.assertEqual(avg_after_2d, 91.0)
        self.assertAlmostEqual(avg_after_2d - avg_before_2d, 48.5, places=1)

        # 3D adrenal glands from BiomedParse-Fine-Tuning/README.md
        before_3d = [70.8, 76.9]
        after_3d = [87.7, 92.6]
        avg_before_3d = round(sum(before_3d) / len(before_3d) + 1e-9, 1)
        avg_after_3d = round(sum(after_3d) / len(after_3d) + 1e-9, 1)
        self.assertEqual(avg_before_3d, 73.9)
        self.assertEqual(avg_after_3d, 90.2)
        self.assertAlmostEqual(avg_after_3d - avg_before_3d, 16.3, places=1)


class TestEvidenceParity(unittest.TestCase):
    """Root README files keep exact names and match source artifact numbers."""

    def test_root_readme_exact_filenames_preserved(self) -> None:
        names = {p.name for p in ROOT.iterdir()}
        self.assertIn("readme.md", names)
        self.assertIn("README-CN.md", names)

    def test_readme_numbers_match_source_artifacts(self) -> None:
        en = (ROOT / "readme.md").read_text(encoding="utf-8")
        cn = (ROOT / "README-CN.md").read_text(encoding="utf-8")
        chapter_en = (CHAPTER / "README.md").read_text(encoding="utf-8")
        for token in (
            "1024",
            "16",
            "300",
            "348",
            "3.11",
            "8000",
            "30",
            "371M",
            "42.5%",
            "91.0%",
            "+48.5%",
            "73.9%",
            "90.2%",
            "+16.3%",
        ):
            self.assertIn(token, en, f"Missing {token} in readme.md")
            self.assertIn(token, cn, f"Missing {token} in README-CN.md")
        for metric in ("42.5%", "91.0%", "+48.5%", "73.9%", "90.2%", "+16.3%"):
            self.assertIn(metric, chapter_en)

    def test_no_unverified_81_percent_claim_in_results(self) -> None:
        sections = [
            ("readme.md", "## Results", "## Steps"),
            ("README-CN.md", "## 实现效果", "## 操作步骤"),
        ]
        for fname, start_hdr, end_hdr in sections:
            text = (ROOT / fname).read_text(encoding="utf-8")
            results_part = text.split(start_hdr, 1)[1].split(end_hdr, 1)[0]
            self.assertNotIn("+81%", results_part, f"Unverified +81% claim found in {fname} Results")


if __name__ == "__main__":
    unittest.main()
