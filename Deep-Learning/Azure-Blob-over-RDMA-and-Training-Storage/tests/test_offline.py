"""Offline tests: no Azure access, Python standard library only.

    python -m unittest discover -s tests

They check that the published numbers come from the published raw files, that the evidence files are the bytes the
run produced, that the templates are complete, and that the English and Chinese pages have the same structure.
"""
from __future__ import annotations

import base64
import hashlib
import ipaddress
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import analyze_rdma  # noqa: E402


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load(rel: str):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


class AnalyzerTests(unittest.TestCase):
    """Each summary is reproduced byte for byte from the raw files."""

    def check(self, script: str, *args: str):
        p = subprocess.run([sys.executable, str(ROOT / "tools" / script), *args, "--check"],
                           capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("PASS", p.stdout)

    def test_storage_summary(self):
        self.check("analyze_storage.py")

    def test_rdma_summary(self):
        self.check("analyze_rdma.py")

    def test_time_and_cost(self):
        self.check("time_and_cost.py")


class ReaderLayoutTests(unittest.TestCase):
    """Step 9 and step 10 collect a run in the layout the VM writes; the analyzers must read it the same way."""

    def run_tool(self, script: str, src: Path, out: Path):
        p = subprocess.run([sys.executable, str(ROOT / "tools" / script), str(src), "--out", str(out)],
                           capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return json.loads(out.read_text(encoding="utf-8"))

    def test_storage_vm_layout(self):
        import shutil
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            res = Path(tmp) / "results"
            (res / "env").mkdir(parents=True)
            for name in ("results.jsonl", "side_measurements.jsonl"):
                shutil.copy(ROOT / "data/storage" / name, res / name)
            shutil.copytree(ROOT / "data/storage/cpu", res / "diag")
            (res / "env/defender_mde_check.txt").write_text("ActiveEnterTimestamp=Sun 2026-12-20 09:47:24 UTC\n")
            got = self.run_tool("analyze_storage.py", res, Path(tmp) / "s.json")
            self.assertEqual(got, load("data/storage/summary.json"))
            (res / "env/defender_mde_check.txt").write_text("ActiveEnterTimestamp=\n")  # Defender for Endpoint not installed
            got = self.run_tool("analyze_storage.py", res, Path(tmp) / "s2.json")
            self.assertIsNone(got["run"]["defender_active_utc"])
            self.assertFalse([k for k in got["summary"] if k.endswith(("@defender_on", "@defender_mixed"))])

    def test_rdma_without_failed_attempts(self):
        import shutil
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            dst = Path(tmp) / "rdma2"
            shutil.copytree(ROOT / "data/rdma/rdma2", dst, ignore=shutil.ignore_patterns("failed_*"))
            got = self.run_tool("analyze_rdma.py", dst, Path(tmp) / "r.json")
            want = load("data/rdma/summary.json")
            self.assertEqual(got["failed_attempts"], {})
            for key in ("summary", "derived", "nfs_over_rdma", "runs", "run"):
                self.assertEqual(got[key], want[key], key)


class RunningExampleTests(unittest.TestCase):
    """The two examples the README follows from raw output to the published number."""

    def test_rdma_write_one_queue_pair(self):
        text = (ROOT / "data/rdma/rdma2/raw/rdmaw1_r1.client.out").read_text(encoding="utf-8")
        self.assertEqual(analyze_rdma.perftest_bw(text), 36.88)
        runs = load("data/rdma/summary.json")["runs"]["rdmaw1"]
        self.assertEqual(sorted(r["gbps"] for r in runs), [36.82, 36.83, 36.88])
        self.assertEqual(load("data/rdma/summary.json")["summary"]["rdmaw1"]["gbps"]["median"], 36.83)

    def test_blobfuse2_big_files_first_run(self):
        lines = (ROOT / "data/storage/runs/T1_big_seq_read_blobfuse2_r1.out").read_text(encoding="utf-8").splitlines()
        tool = json.loads(next(l for l in lines if l.startswith('{"files"')))
        self.assertEqual((tool["files"], tool["bytes"], tool["errors"]), (256, 256 * 2**30, 0))
        self.assertEqual(round(tool["bytes"] / tool["seconds"] / 1e9, 3), 6.485)
        rec = next(json.loads(l) for l in (ROOT / "data/storage/results.jsonl").read_text(encoding="utf-8").splitlines()
                   if '"T1_big_seq_read"' in l and '"blobfuse2"' in l and '"run": 1' in l)
        self.assertEqual(rec["GBps"], 6.485)


class EvidenceTests(unittest.TestCase):
    def test_rdma_manifest(self):
        base = ROOT / "data/rdma"
        n = 0
        for line in (base / "rdma2/manifest.sha256").read_text(encoding="utf-8").splitlines():
            h, rel = line.split(None, 1)
            if rel.endswith("manifest.sha256"):
                continue  # written while the list was being made
            self.assertEqual(sha(base / rel), h, rel)
            n += 1
        self.assertEqual(n, 189)

    def test_projection_hashes(self):
        files = load("data/storage/PROJECTION.json")["files"]
        self.assertGreater(len(files), 300)
        for f in files:
            self.assertEqual(sha(ROOT / f["path"]), f["public_sha256"], f["path"])

    def test_icons_and_figures(self):
        ledger = load("tools/figures/icons/icons-ledger.json")
        for icon in ledger["icons"]:
            self.assertEqual(sha(ROOT / "tools/figures/icons" / icon["file"]), icon["sha256"], icon["file"])
        for name, meta in load("images/SOURCES.json")["files"].items():
            self.assertEqual(sha(ROOT / "images" / name), meta["sha256"], name)

    def test_no_failed_storage_run(self):
        s = load("data/storage/summary.json")
        self.assertEqual(s["run"]["failed_or_error_runs"], 0)
        self.assertEqual(s["run"]["records"], 61)


class TemplateTests(unittest.TestCase):
    def params_used(self, t):
        return set(re.findall(r"parameters\('(\w+)'\)", json.dumps(t)))

    def test_parameters_declared(self):
        for name in ("main.json", "vm2.json"):
            t = load(f"infra/{name}")
            self.assertEqual(self.params_used(t), set(t["parameters"]), name)

    def test_guest_rdma_nics(self):
        for name, size in (("main.json", "Standard_D96ds_v6"), ("vm2.json", "Standard_E48ds_v6")):
            t = load(f"infra/{name}")
            nics = [r for r in t["resources"] if r["type"] == "Microsoft.Network/networkInterfaces"]
            self.assertEqual(len(nics), 1)
            self.assertEqual(nics[0]["apiVersion"], "2026-07-01")
            self.assertTrue(nics[0]["properties"]["enableGuestRdma"])
            self.assertTrue(nics[0]["properties"]["enableAcceleratedNetworking"])
            vm = next(r for r in t["resources"] if r["type"] == "Microsoft.Compute/virtualMachines")
            self.assertEqual(vm["properties"]["hardwareProfile"]["vmSize"], size)
            self.assertEqual(vm["properties"]["storageProfile"]["imageReference"]["offer"], "ubuntu-24_04-lts")

    def test_cloud_init_matches_custom_data(self):
        vm = next(r for r in load("infra/main.json")["resources"] if r["type"] == "Microsoft.Compute/virtualMachines")
        custom = base64.b64decode(vm["properties"]["osProfile"]["customData"])
        self.assertEqual(custom, (ROOT / "infra/cloud-init.yaml").read_bytes())

    def test_amlfs(self):
        aml = next(r for r in load("infra/main.json")["resources"] if r["type"] == "Microsoft.StorageCache/amlFilesystems")
        self.assertEqual(aml["sku"]["name"], "AMLFS-Durable-Premium-500")
        self.assertEqual(aml["properties"]["storageCapacityTiB"], 12)


class PageTests(unittest.TestCase):
    PAGES = [("README.md", "README_CN.md"), ("docs/RESULTS.md", "docs/RESULTS_CN.md"),
             ("docs/TESTING.md", "docs/TESTING_CN.md")]

    def test_same_structure(self):
        for en, cn in self.PAGES:
            h_en = [len(m) for m in re.findall(r"^(#+) ", (ROOT / en).read_text(encoding="utf-8"), re.M)]
            h_cn = [len(m) for m in re.findall(r"^(#+) ", (ROOT / cn).read_text(encoding="utf-8"), re.M)]
            self.assertEqual(h_en, h_cn, f"{en} / {cn}: heading levels differ")

    def test_six_results(self):
        for page, word in (("README.md", "### Result "), ("README_CN.md", "### 结果 ")):
            text = (ROOT / page).read_text(encoding="utf-8")
            self.assertEqual(len(re.findall("^" + re.escape(word) + r"\d", text, re.M)), 6, page)

    def test_relative_links(self):
        for page in [p for pair in self.PAGES for p in pair] + ["NOTICE.md"]:
            path = ROOT / page
            text = re.sub(r"```.*?```", "", path.read_text(encoding="utf-8"), flags=re.S)
            for target in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", text) + re.findall(r'src="([^"]+)"', text):
                if "://" in target or target.startswith("mailto:"):
                    continue
                self.assertTrue((path.parent / target).exists(), f"{page}: {target}")


class PrivacyTests(unittest.TestCase):
    def files(self):
        return [p for p in ROOT.rglob("*") if p.is_file() and "__pycache__" not in p.parts]

    def test_no_public_ip(self):
        pat = re.compile(rb"(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3})(?![\d.])")
        for p in self.files():
            for m in pat.finditer(p.read_bytes()):
                if m.group(1) == b"1.0.0.0":  # contentVersion of the ARM templates
                    continue
                try:
                    ip = ipaddress.ip_address(m.group(1).decode())
                except ValueError:
                    continue
                self.assertFalse(ip.is_global, f"{p.relative_to(ROOT)}: {ip}")

    def test_no_account_or_subscription(self):
        acct = re.compile(rb"https://([a-z0-9]{3,24})\.(blob|privatelink\.blob)\.core\.windows\.net")
        sub, key = b"/" + b"subscriptions/", b"ssh-" + b"ed25519 AAAA"  # split so this file does not match itself
        for p in self.files():
            b = p.read_bytes()
            names = {m.group(1) for m in acct.finditer(b)} - {b"acct"}  # blobbench.cpp's usage line says "acct"
            self.assertFalse(names, f"{p.relative_to(ROOT)}: concrete storage account")
            self.assertNotIn(sub, b, str(p.relative_to(ROOT)))
            self.assertNotIn(key, b, str(p.relative_to(ROOT)))


if __name__ == "__main__":
    unittest.main()
