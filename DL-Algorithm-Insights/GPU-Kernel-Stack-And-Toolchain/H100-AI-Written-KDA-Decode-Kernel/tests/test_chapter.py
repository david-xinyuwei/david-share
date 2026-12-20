"""Offline checks of the chapter (Python standard library only; no GPU, network or model calls).

  python3 -m unittest discover -s tests
"""
import ast
import hashlib
import importlib.util
import json
import pathlib
import re
import shutil
import subprocess
import sys
import unittest
import warnings

CH = pathlib.Path(__file__).resolve().parent.parent
RUN = CH / "runs" / "2026-12-19_kda_decode_h100"
sys.path.insert(0, str(CH / "scripts"))
import agent_loop  # noqa: E402


def load(p):
    return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class RunFiles(unittest.TestCase):
    def test_published_files_match_their_hashes(self):
        listed = {}
        for line in (RUN / "published_files.sha256").read_text(encoding="utf-8").splitlines():
            h, rel = line.split("  ", 1)
            listed[rel] = h
        on_disk = {str(p.relative_to(RUN)).replace("\\", "/") for p in RUN.rglob("*") if p.is_file()} - {"published_files.sha256"}
        self.assertEqual(set(listed), on_disk)
        for rel, h in listed.items():
            self.assertEqual(hashlib.sha256((RUN / rel).read_bytes()).hexdigest(), h, rel)

    def test_return_check_and_vm_manifest(self):
        rc = load(RUN / "return_check.json")
        self.assertTrue(rc["pass"])
        self.assertEqual(rc["tgz_sha256_vm"], rc["tgz_sha256_local"])
        manifest = (RUN / "manifest_vm.sha256").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(manifest), rc["files"])
        renamed = [ln.split(" <- ")[::-1] for ln in (RUN / "results" / "CACHE_NAMES.txt").read_text(encoding="utf-8").splitlines()
                   if " <- " in ln]
        kept = 0
        for line in manifest:
            h, rel = line.split(None, 1)
            for old, new in renamed:
                rel = rel.replace(old + "/", new + "/")
            p = RUN / rel
            if p.is_file():
                kept += 1
                self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(), h, rel)
        self.assertGreater(kept, 60)

    def test_summary_is_up_to_date(self):
        ms = module(CH / "runs" / "make_summary.py", "make_summary")
        self.assertEqual(ms.dump(ms.build(RUN)), (CH / "runs" / "summary.json").read_bytes())


class WriterLoopAsRun(unittest.TestCase):
    """The published loop builds the same messages the model received on 19 December 2026."""

    def test_first_messages(self):
        for st in (1, 2):
            sent = load(RUN / f"stage{st}" / "messages.json")[0]
            self.assertEqual(sent["role"], "user")
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", ResourceWarning)  # the loop reads its files with open().read(), as it ran
                built = agent_loop.first_message(st)
            self.assertEqual(built, sent["content"], f"stage {st}")

    def test_code_files_come_from_the_answers(self):
        for st in (1, 2):
            msgs = load(RUN / f"stage{st}" / "messages.json")
            for rd in load(RUN / f"stage{st}" / "state.json")["rounds"]:
                n = rd["round"]
                answer = (RUN / f"stage{st}" / f"r{n:02d}.response.md").read_text(encoding="utf-8")
                self.assertEqual(msgs[2 * n - 1], {"role": "assistant", "content": answer})
                self.assertEqual(agent_loop.extract_code(answer), (RUN / f"stage{st}" / f"r{n:02d}.py").read_text(encoding="utf-8"))

    def test_feedback_best_and_stop_rule(self):
        for st, last in ((1, 4), (2, 6)):
            msgs = load(RUN / f"stage{st}" / "messages.json")
            state = load(RUN / f"stage{st}" / "state.json")
            best, no_gain, stop = None, 0, None
            for rd in state["rounds"]:
                n = rd["round"]
                res = load(RUN / f"stage{st}" / f"r{n:02d}.json")
                m = res.get("metrics") or {}
                if res.get("status") == "PASS" and (not best or m["t_us"] < best["t_us"] * 0.99):
                    best = {"round": n, "file": f"r{n:02d}.py", "t_us": m["t_us"], "sol": m.get("sol_score"), "speedup": m.get("speedup_vs_baseline")}
                    no_gain = 0
                elif best:
                    no_gain += 1
                self.assertEqual(msgs[2 * n]["content"], agent_loop.feedback(n, res, True, best), f"stage {st} round {n}")
                if no_gain >= agent_loop.PATIENCE:
                    stop = n
                    break
            self.assertEqual(stop, last)
            self.assertEqual(best, state["best"])
            self.assertEqual(state["stop_reason"], "3 rounds without a 1% gain")
            self.assertEqual(len(msgs), 2 * last + 1)


class Numbers(unittest.TestCase):
    S = load(CH / "runs" / "summary.json")

    def test_bytes_floor_and_bandwidth(self):
        t = self.S["task"]
        self.assertEqual(t["min_bytes"], 2 * 8 * 96 * 128 * 128 * 4 + 8 * 96 * (4 * 128 + 128) * 2 + 8 * 96 * 2 + 96 * 4 + 96 * 128 * 4)
        self.assertAlmostEqual(t["t_sol_us"], t["min_bytes"] / 3.9e12 * 1e6, places=3)
        f = self.S["finals"]["ai_stage1_best"]
        self.assertEqual((f["candidate_us"], f["fla_us"]), (33.889, 35.696))
        self.assertEqual(round(f["fla_us"] / f["candidate_us"], 3), 1.053)
        self.assertEqual(round(100 * t["min_bytes"] / (f["candidate_us"] * 1e-6) / 3.9e12, 1), 76.9)
        self.assertEqual(round(t["min_bytes"] / (f["candidate_us"] * 1e-6) / 1e12, 2), 3.0)
        b = self.S["bandwidth"]
        self.assertEqual(round(t["min_bytes"] / (self.S["calibrate"]["copy_GBps"] * 1e9) * 1e6, 2), b["copy_floor_us"])
        self.assertEqual(round(100 * b["copy_floor_us"] / f["candidate_us"]), 87)
        self.assertEqual(round(f["fla_us"] / 1.2125, 2), b["openai_kda_target_us"])

    def test_controls_and_versions(self):
        c = self.S["controls"]
        self.assertEqual(c["pos_simple"]["status"], "PASS")
        self.assertEqual(c["neg_C1_torch_math"]["status"], "FAIL_C1_STATIC")
        for n in ("neg_C2_skip_state", "neg_C3_bf16_state", "neg_C7_cache"):
            self.assertEqual(c[n]["status"], "FAIL_C2_C3_C5_CORRECTNESS", n)
        self.assertEqual(self.S["controls_rejected"], 4)
        self.assertEqual((self.S["round_totals"]["versions"], self.S["round_totals"]["passed"]), (10, 10))

    def test_machine_code_table(self):
        s = self.S["sass"]
        self.assertEqual([s[k]["instructions"] for k in ("ai_stage1_best", "hand_written", "fla")], [496, 560, 1312])
        self.assertEqual([s[k]["registers"] for k in ("ai_stage1_best", "hand_written", "fla")], [72, 72, 161])
        self.assertEqual([s[k]["first_LDG_128_index"] for k in ("ai_stage1_best", "hand_written", "fla")], [86, 135, 103])


class PublicFiles(unittest.TestCase):
    TEXT = (".py", ".md", ".sh", ".json", ".log", ".txt", ".sha256", ".ttir", ".ttgir", ".llir", ".ptx")
    PATTERNS = [r"/subscr" r"iptions/[0-9a-f]{8}-", r"[\w-]+\.cloud" r"app\.azure\.com", r"Ocp-A" r"pim", r"\bsk-[A-Za-z0-9]{20,}",
                r"\b(10|192\.168|172\.(1[6-9]|2\d|3[01]))\.\d+\.\d+\.\d+\b", r"AccountKey=", r"BEGIN [A-Z ]*PRIVATE KEY"]

    def test_no_private_values(self):
        for p in CH.rglob("*"):
            if p.is_file() and p.name.endswith(self.TEXT) and p.name != "pip_freeze.txt" and "tests" not in p.parts:
                text = p.read_text(encoding="utf-8", errors="replace")
                for pat in self.PATTERNS:
                    self.assertIsNone(re.search(pat, text), f"{pat} in {p.relative_to(CH)}")

    def test_scripts_parse(self):
        for p in list(CH.rglob("*.py")):
            ast.parse(p.read_text(encoding="utf-8"), str(p))
        bash = shutil.which("bash")
        if bash and sys.platform != "win32":
            for p in (CH / "scripts" / "vm_up.sh", RUN / "vm" / "run_vm.sh"):
                self.assertEqual(subprocess.run([bash, "-n", str(p)]).returncode, 0, p.name)


if __name__ == "__main__":
    unittest.main()
