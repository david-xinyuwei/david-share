"""Offline tests: no Azure call, no network. Run from the repository folder:

    python -m unittest discover -s tests -v

They check that the published numbers can be rebuilt from the published records, that the pages quote the
generated tables, that every picture and link exists, and that no private identifier is in the repository.
The measurement script needs the Azure SDK; the one test that imports it is skipped when the SDK is missing."""
import hashlib
import importlib.util
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import build_results as br  # noqa: E402

PAGES = ["README.md", "README_CN.md", "docs/RESULTS.md", "docs/RESULTS_CN.md", "docs/TESTING.md", "docs/TESTING_CN.md"]
TEXT_SUFFIXES = {".md", ".py", ".json", ".jsonl", ".txt", ".gitattributes", ".gitignore"}


def read(rel: str) -> str:
    return (REPO / rel).read_text(encoding="utf-8")


def has_sdk() -> bool:
    try:
        return importlib.util.find_spec("azure.containerapps.sandbox") is not None
    except ModuleNotFoundError:
        return False


class Helpers(unittest.TestCase):
    def test_shorten_keeps_first_8_hex_digits(self):
        made_up = "1d61ee2b" + "-0c3e-4f6a-9d2b-8e7f6a5b4c3d"  # split so that the privacy scan does not match this file
        self.assertEqual(br.shorten(f"id {made_up} end"), "id 1d61ee2b end")
        self.assertEqual(br.shorten("no guid here"), "no guid here")

    def test_st_median_range_and_percentiles(self):
        s = br.st([3, 1, 2])
        self.assertEqual((s["n"], s["median_ms"], s["min_ms"], s["max_ms"]), (3, 2, 1, 3))
        self.assertNotIn("p90_ms", s)
        s = br.st(list(range(1, 101)))
        self.assertEqual((s["p90_ms"], s["p99_ms"]), (90, 99))  # nearest rank
        self.assertEqual(br.st([0.5, 0.7], "s")["median_s"], 0.6)
        self.assertEqual(br.st([None, "x"]), {"n": 0})

    def test_under_counts_values_below_one_second(self):
        self.assertEqual(br.under([999.9, 1000.0, 1200, None]), "1/3")


class RecordsAndSummary(unittest.TestCase):
    def test_raw_records_cover_every_test_and_client(self):
        names = {p.name for p in (REPO / "results" / "raw").iterdir()}
        for test in ("boot", "suspend", "fork"):
            for client in ("laptop", "inregion"):
                self.assertIn(f"{test}_{client}.jsonl", names)
        for name in ("wake_laptop.jsonl", "burst_inregion.jsonl", "burst1000_inregion_per_sandbox.json"):
            self.assertIn(name, names)

    def test_summary_rebuilds_from_the_records(self):
        self.assertEqual(br.summarize(), json.loads(read("results/summary.json")))

    def test_tables_rebuild_from_the_summary(self):
        s = br.summarize()
        for lang in ("en", "zh"):
            self.assertEqual(br.tables(s, lang), read(f"results/tables_{lang}.md"), lang)

    def test_burst_of_1000_had_no_failure_and_no_throttling(self):
        b = json.loads(read("results/summary.json"))["burst"]["1000"]
        self.assertEqual((b["requested"], b["running"], b["failed"], b["retries_429"]), (1000, 1000, 0, 0))
        rows = json.loads(read("results/raw/burst1000_inregion_per_sandbox.json"))
        self.assertEqual(len({r["sandbox_id"] for r in rows if r.get("sandbox_id")}), 1000)

    def test_memory_mode_keeps_processes_and_disk_mode_does_not(self):
        sus = json.loads(read("results/summary.json"))["suspend"]
        for client in ("laptop", "inregion"):
            self.assertEqual(sus[client]["Memory"]["same_boot_id"], "10/10")
            self.assertEqual(sus[client]["Memory"]["same_process_alive"], "10/10")
            self.assertEqual(sus[client]["Disk"]["same_boot_id"], "0/10")
            self.assertEqual(sus[client]["Disk"]["disk_marker_kept"], "10/10")

    def test_every_clone_carries_the_source_process(self):
        fork = json.loads(read("results/summary.json"))["fork"]
        for client in ("laptop", "inregion"):
            for k in ("10", "25"):
                self.assertEqual(fork[client][k]["source_process_alive"], f"{k}/{k}")
                self.assertEqual(fork[client][k]["same_boot_id_as_source"], f"{k}/{k}")


class NewRun(unittest.TestCase):
    """A reader's own run, here made of copies of the published PC records: it gets its own report, and records of
    more than one run are refused before they can mix."""

    def make_run(self, root: Path, tests=("boot", "suspend", "fork", "wake")) -> Path:
        raw = root / "perf1" / "raw"
        raw.mkdir(parents=True)
        for test in tests:
            for suffix in (".jsonl", "_summary.json"):
                shutil.copy(REPO / "results" / "raw" / f"{test}_laptop{suffix}", raw / f"{test}_laptop{suffix}")
        return root / "perf1"

    def import_and_build(self, run: Path, charts: bool) -> Path:
        self.assertEqual(br.main(["import", "--raw", str(run)]), 0)
        out = run / "report"
        self.assertEqual(br.main(["build", "--records", str(run / "records"), "--out", str(out)]
                                 + ([] if charts else ["--no-charts"])), 0)
        return out

    def test_a_pc_only_run_gets_its_own_report(self):
        published = {p: read(p) for p in ("results/summary.json", "results/tables_en.md")}
        with tempfile.TemporaryDirectory() as tmp:
            out = self.import_and_build(self.make_run(Path(tmp)), charts=False)
            s = json.loads((out / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual((set(s["boot"]), s["burst"]), ({"laptop"}, {}))
            table = (out / "tables_en.md").read_text(encoding="utf-8")
            self.assertIn("| Client on your PC | Client in the region (a sandbox) | Runs (PC + region) |", table)
            self.assertIn("| 10 + 0 |", table)
            self.assertNotIn("Beijing", table)
        self.assertEqual({p: read(p) for p in published}, published)

    @unittest.skipUnless(importlib.util.find_spec("matplotlib"), "matplotlib not installed")
    def test_charts_of_a_pc_only_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = self.import_and_build(self.make_run(Path(tmp)), charts=True)
            self.assertEqual(sorted(p.name for p in out.glob("*.png")), ["time-to-ready-en.png", "time-to-ready-zh.png"])

    def test_two_runs_in_one_file_are_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = self.make_run(Path(tmp), tests=("boot",))
            f = run / "raw" / "boot_laptop.jsonl"
            f.write_text(f.read_text(encoding="utf-8") * 2, encoding="utf-8", newline="\n")
            with self.assertRaises(SystemExit) as e:
                br.main(["import", "--raw", str(run)])
            self.assertIn("2 warm-up lines", str(e.exception))
            self.assertFalse((run / "records").exists())

    def test_two_run_tags_are_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = self.make_run(Path(tmp), tests=("boot", "suspend"))
            f = run / "raw" / "suspend_laptop_summary.json"
            f.write_text(f.read_text(encoding="utf-8").replace('"run_tag": "perf1128"', '"run_tag": "other"'),
                         encoding="utf-8", newline="\n")
            with self.assertRaises(SystemExit) as e:
                br.main(["import", "--raw", str(run)])
            self.assertIn("run tags other, perf1128", str(e.exception))

    def test_an_unfinished_test_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = self.make_run(Path(tmp), tests=("boot",))
            (run / "raw" / "boot_laptop_summary.json").unlink()
            with self.assertRaises(SystemExit) as e:
                br.main(["import", "--raw", str(run)])
            self.assertIn("the test did not finish", str(e.exception))

    def test_a_second_import_into_the_same_folder_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = self.make_run(Path(tmp), tests=("boot",))
            self.assertEqual(br.main(["import", "--raw", str(run)]), 0)
            with self.assertRaises(SystemExit) as e:
                br.main(["import", "--raw", str(run)])
            self.assertIn("already holds records", str(e.exception))


class Pages(unittest.TestCase):
    def test_readme_quotes_the_generated_tables(self):
        for page, lang in (("README.md", "en"), ("README_CN.md", "zh")):
            text = read(page)
            for line in read(f"results/tables_{lang}.md").splitlines():
                if line.strip():
                    self.assertIn(line, text, f"{page} lacks the generated row: {line[:60]}")

    def test_relative_links_and_images_exist(self):
        for page in PAGES:
            base = (REPO / page).parent
            for target in re.findall(r"\]\((?!https?://|#)([^)#\s]+)", read(page)) + re.findall(r'<img src="([^"]+)"', read(page)):
                path = (base / target).resolve()
                if "Azure-Agent-Sandbox-Hosting" in target:
                    continue  # sibling folder of the monorepo, outside this repository's checkout
                self.assertTrue(path.exists(), f"{page}: missing {target}")

    def test_sources_ledger_matches_every_image(self):
        ledger = {e["file"]: e for e in json.loads(read("images/SOURCES.json"))}
        for p in (REPO / "images").glob("*.png"):
            rel = f"images/{p.name}"
            self.assertIn(rel, ledger, rel)
            self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(), ledger[rel]["sha256"], rel)

    def test_official_facts_name_their_source(self):
        facts = json.loads(read("results/official_facts.json"))
        for key, claim in facts["claims"].items():
            self.assertTrue(claim["url"].startswith("https://"), key)
        for key in ("limits", "tiers", "price"):
            self.assertTrue(facts[key]["url"].startswith("https://"), key)

    def test_language_twins_have_the_same_sections(self):
        for en, zh in (("README.md", "README_CN.md"), ("docs/RESULTS.md", "docs/RESULTS_CN.md"), ("docs/TESTING.md", "docs/TESTING_CN.md")):
            count = lambda t: [len(re.findall(rf"^{h} ", t, re.M)) for h in ("##", "###")]
            self.assertEqual(count(read(en)), count(read(zh)), f"{en} vs {zh}")


class Privacy(unittest.TestCase):
    # The run's subscription, tenant and managed-identity prefixes are split so that this file does not match itself.
    PATTERNS = [r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", "daa3" + "ab38", "16b3" + "c013",
                "24f3" + "5108", r"[A-Za-z0-9._%+-]+@(micro" + r"soft|outlook|126)\.com", "MCA" + "PS", r"/subscriptions/[0-9a-f]"]

    def test_no_private_identifier_in_any_text_file(self):
        for p in REPO.rglob("*"):
            if p.is_file() and (p.suffix in TEXT_SUFFIXES or p.name in TEXT_SUFFIXES) and ".git" not in p.parts:
                text = p.read_text(encoding="utf-8", errors="replace")
                text = re.sub(r"https://medius\.microsoft\.com/\S+", "", text)  # public recording; its asset ID is a GUID
                for pat in self.PATTERNS:
                    self.assertIsNone(re.search(pat, text), f"{p.relative_to(REPO)} matches {pat}")


@unittest.skipUnless(has_sdk(), "azure-containerapps-sandbox not installed")
class Probe(unittest.TestCase):
    def test_parse_probe_reads_the_guest_line(self):
        import aca_sbx_perf
        g = aca_sbx_perf.parse_probe("uptime=0.92 boot_id=de067774 counter=NA pid=NA pid_state=gone marker=NA")
        self.assertEqual((g["uptime"], g["boot_id"], g["counter"], g["pid_state"]), (0.92, "de067774", "NA", "gone"))
        g = aca_sbx_perf.parse_probe("uptime=15.4 boot_id=1184a31f counter=42 pid=16 pid_state=alive marker=x")
        self.assertEqual((g["counter"], g["pid"]), (42, "16"))


if __name__ == "__main__":
    unittest.main()
