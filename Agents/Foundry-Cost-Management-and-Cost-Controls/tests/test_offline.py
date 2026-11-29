"""Offline tests: no sign-in, no network. Run from the project folder: python -m unittest discover -s tests"""
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROWS = ROOT / "results" / "rows"
SUMMARY = json.loads((ROOT / "results" / "summary.json").read_text(encoding="utf-8"))
PAGES = ["README.md", "README_CN.md", "docs/RESULTS.md", "docs/RESULTS_CN.md", "docs/TESTING.md", "docs/TESTING_CN.md"]
PAIRS = [("README.md", "README_CN.md"), ("docs/RESULTS.md", "docs/RESULTS_CN.md"), ("docs/TESTING.md", "docs/TESTING_CN.md")]
VARIABLES = ["AZURE_SUBSCRIPTION_ID", "AZURE_RESOURCE_GROUP", "FOUNDRY_RESOURCE", "COST_CONTROL", "COVERED_DEPLOYMENT",
             "UNCOVERED_DEPLOYMENT", "EVENTGRID_TOPIC", "SERVICEBUS_NAMESPACE", "APPINSIGHTS", "LOG_ANALYTICS"]


def jsonl(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def text(page):
    return (ROOT / page).read_text(encoding="utf-8")


def slug(heading):
    return re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")


def run(args, env=None):
    return subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", env=env)


class Offline(unittest.TestCase):
    def test_summary_and_tables_are_current(self):
        p = run(["scripts/build_results.py", "--check"])
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_output_files_give_the_same_runs(self):
        req, alerts = jsonl(ROWS / "requests.jsonl"), jsonl(ROWS / "alerts.jsonl")
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("run3", "run3b"):
                with open(Path(tmp) / f"{name}_requests.jsonl", "w", encoding="utf-8") as f:
                    for r in (r for r in req if r["run"] == name):
                        rec = {k: v for k, v in r.items() if k not in ("run", "sent_utc", "error")}
                        f.write(json.dumps({"label": name, **rec}) + "\n")
            with open(Path(tmp) / "run3_alerts.jsonl", "w", encoding="utf-8") as f:
                for i, x in enumerate(a for a in alerts if a["run"] in ("run1", "run3", "run3b")):
                    enq = dt.datetime.fromisoformat(x["enqueued_utc"]).strftime("%a, %d %b %Y %H:%M:%S GMT")
                    f.write(json.dumps({"received_utc": x["received_utc"], "enqueued_utc": enq, "event": {
                        "id": str(i), "type": x["type"], "subject": x["subject"], "time": x["event_time"], "data": x["data"]}}) + "\n")
            p = run(["scripts/build_results.py", "--rows", tmp, "--out", str(Path(tmp) / "summary.json")])
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            mine = json.loads((Path(tmp) / "summary.json").read_text(encoding="utf-8"))
        for name in ("run3", "run3b"):
            self.assertEqual(mine["runs"][name], SUMMARY["runs"][name], name)

    def test_every_run_was_blocked(self):
        self.assertEqual(list(SUMMARY["runs"]), ["run1", "run2", "run3", "run3b"])
        for name, r in SUMMARY["runs"].items():
            self.assertEqual((r["block_status"], r["block_error_code"]), (429, "budget_exceeded"), name)
            self.assertTrue(all(s == 429 for s in r["after_block_statuses"]), name)

    def test_overshoot_is_at_most_two_requests(self):
        one = SUMMARY["environment"]["per_request_cost_usd"]
        for name, r in SUMMARY["runs"].items():
            self.assertGreater(r["overshoot_usd"], 0, name)
            self.assertLessEqual(r["overshoot_usd"], 2 * one + 1e-9, name)

    def test_one_alert_per_request_past_threshold(self):
        for name, r in SUMMARY["runs"].items():
            self.assertEqual(r["alerts"], r["admitted_at_or_over_threshold"], name)
        self.assertEqual(sum(r["alerts"] for r in SUMMARY["runs"].values()), SUMMARY["totals"]["alert_events"])

    def test_uncovered_deployment_is_not_affected(self):
        checks = [u for r in SUMMARY["runs"].values() for u in r["uncovered"]]
        self.assertEqual(len(checks), 3)
        for u in checks:
            self.assertEqual((u["status"], u["has_budget_headers"]), (200, False))

    def test_bill_tokens_match_metrics(self):
        for day, deps in SUMMARY["bill"].items():
            for dep, b in deps.items():
                self.assertEqual(b["bill_input_tokens"] + b["bill_cached_tokens"], b["input_tokens"], (day, dep))
                self.assertEqual(b["bill_output_tokens"], b["output_tokens"], (day, dep))

    def test_estimate_is_tokens_times_price(self):
        for u in json.loads((ROWS / "usage_vs_bill.json").read_text(encoding="utf-8")):
            price = {m["kind"]: m["price"]["usd_per_token"] for m in u["bill_meters"]}
            est = u["metrics"]["InputTokens"] * price["input"] + u["metrics"]["OutputTokens"] * price["output"]
            self.assertAlmostEqual(est, u["thr979_estimate_usd"], places=6)

    def test_pages_quote_the_summary(self):
        for page in ("README.md", "README_CN.md"):
            body = text(page)
            for name, r in SUMMARY["runs"].items():
                for quoted in (f"#{r['block_request']}", f"{r['final_consumed_usd']}", f"{r['overshoot_pct']:.2f}"):
                    self.assertIn(quoted, body, (page, name))

    def test_languages_have_the_same_structure(self):
        def shape(page):
            body = text(page)
            imgs = sorted(re.sub(r"-(en|zh)\.png$", ".png", s) for s in re.findall(r'<img src="([^"]+)"', body))
            files = sorted({re.sub(r"_CN\.md$", ".md", m) for m in re.findall(r"\]\(([^)#\s]+)", body)
                            if not m.startswith("http")})
            tables = len(re.findall(r"^\|(?:\s*:?-+:?\s*\|)+\s*$", body, re.M))
            return imgs, files, tables, body.count("```") // 2
        for en, zh in PAIRS:
            self.assertEqual(shape(en), shape(zh), (en, zh))

    def test_links_and_anchors_resolve(self):
        for page in PAGES:
            base = (ROOT / page).parent
            for target in re.findall(r"\]\(([^)\s]+)\)", text(page)) + re.findall(r'<img src="([^"]+)"', text(page)):
                if target.startswith(("http://", "https://")):
                    continue
                path, _, anchor = target.partition("#")
                dest = (base / path).resolve() if path else ROOT / page
                self.assertTrue(dest.exists(), (page, target))
                if anchor:
                    heads = {slug(h) for h in re.findall(r"^#{1,4} (.+)$", dest.read_text(encoding="utf-8"), re.M)}
                    self.assertIn(anchor, heads, (page, target))

    def test_images_are_listed_in_sources(self):
        listed = {s["file"]: s["sha256"] for s in json.loads((ROOT / "images" / "SOURCES.json").read_text(encoding="utf-8"))}
        for img in sorted((ROOT / "images").glob("*.png")):
            key = f"images/{img.name}"
            self.assertIn(key, listed)
            self.assertEqual(hashlib.sha256(img.read_bytes()).hexdigest(), listed[key], key)

    def test_no_private_identifier(self):
        bad = re.compile("|".join(["08f9" + "5cfd", "9812" + "d5f8", "mc-" + "exp", "pri" + "22", "pri" + "2022", "mng" + "env", "ad" + "min@",
                                   "onmicro" + "soft", r"(?<!david-)xinyu" + "wei", "d8974" + "6e3"]), re.I)
        for f in ROOT.rglob("*"):
            if f.is_file() and f.suffix in (".md", ".py", ".json", ".jsonl", ".txt", "") and ".git" not in f.parts:
                found = bad.search(f.read_text(encoding="utf-8", errors="replace"))
                self.assertIsNone(found, (str(f.relative_to(ROOT)), found and found.group(0)))

    def test_scripts_start_without_azure(self):
        env = {k: v for k, v in os.environ.items() if k not in VARIABLES}
        for script in sorted((ROOT / "scripts").glob("*.py")):
            if script.name == "common.py":
                continue
            p = run([f"scripts/{script.name}", "--help"], env)
            self.assertEqual(p.returncode, 0, (script.name, p.stderr[-300:]))
        p = run(["scripts/cost_control.py", "show"], env)
        self.assertEqual(p.returncode, 1)
        self.assertIn("Set the environment variable AZURE_SUBSCRIPTION_ID", p.stderr)


if __name__ == "__main__":
    unittest.main()
