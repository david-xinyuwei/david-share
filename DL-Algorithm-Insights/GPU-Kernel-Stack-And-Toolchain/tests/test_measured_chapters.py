"""Offline checks for the two measured chapters, H100-PyTorch-Operator-to-Kernel and
MI300X-FlyDSL-GEMM-and-PyTorch-Kernels.

Python standard library only; no GPU and no network. Verifies:
  1. Pages, figures, run folders, scripts and data files exist and parse; every relative link resolves.
  2. The running examples (y = x * w + 2 and C[3,5] = 768) in the raw outputs, down to the register trace.
  3. Figures the pages derive from run values (bytes, bandwidth, TFLOPS, ratios, workgroups).
  4. VM time and cost: runs.json from its power timestamps, and the cost column of both pages.
  5. Every number of each Results list and of each Result section is in the run folders of that result (raw dumps
     left out), is quoted by another result from its own folders, or is a derived figure checked here; the English
     and Chinese pages carry the same Results numbers.
  6. No subscription path or ID, other GUID, SSH target or Windows path in the chapters.
"""

from __future__ import annotations

import ast
import csv
import datetime
import json
import math
import pathlib
import re
import struct
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
H100 = ROOT / "H100-PyTorch-Operator-to-Kernel"
MI = ROOT / "MI300X-FlyDSL-GEMM-and-PyTorch-Kernels"
CHAPTERS = (H100, MI)
PAGES = (("README.md", "Results", "Time and cost"), ("README-CN.md", "实现效果", "耗时与费用"))
FIGURES = {H100: "images/h100-test-setup.svg", MI: "images/mi300x-test-setup.svg"}
RESULT_COUNT = {H100: 5, MI: 6}
TEXT_SUFFIXES = {".py", ".sh", ".md", ".txt", ".log", ".json", ".csv", ".tsv", ".s", ".mlir", ".ll", ".cu", ".hip",
                 ".sha256", ".svg", ".yaml"}
NUMBER = re.compile(r"(?<![\w.#\-/])(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:e-\d+)?(?!\w)(?!\.\d)")
DATA_NUMBER = re.compile(r"\d+(?:\.\d+)?(?:e-\d+)?")
# Raw dumps the pages never quote directly (probe samples, Chrome traces, version listings). Their thousands of
# values would let a mistyped page number match by chance, so they are left out of the evidence index.
RAW_DUMPS = re.compile(r"/out/probe/[^/]+\.csv$|/out/trace2?_[a-z_]+\.json$|/out/versions\.log$")

# Bandwidth = bytes / kernel time, as stated on the H100 page: (kernel time in µs, GB/s on the page).
BANDWIDTH = {
    805_306_368: ((221.41, 3637.2), (221.92, 3628.8), (276.74, 2910.0), (275.91, 2918.7), (224.35, 3589.5),
                  (221.47, 3636.2), (225.86, 3565.5), (261.41, 3080.6), (347.88, 2314.9), (221.60, 3634.1),
                  (221.76, 3631.4), (222.53, 3618.9), (31368.51, 25.7), (354.28, 2273.1), (231.68, 3475.9)),
    1_342_177_280: ((375.02, 3578.9),),
}
# Figures on the pages computed from run values; each one is recomputed in DerivedFigureTests.
DERIVED = {
    H100: {"1.41", "1.74", "15.9", "40", "3636.2", "93", "135", "67108864", "2.01", "372.5", "8388608", "48.3",
           "182.55", "3.1", "1.66", "1.67", "2.2", "4.1"}
    | {f"{gbs:.1f}" for pairs in BANDWIDTH.values() for _, gbs in pairs},
    MI: {"1406", "75", "404", "101", "305", "69", "77"},
}
# Vendor specifications the pages cite with a link: H100 NVL memory bandwidth 3.9 TB/s.
EXTERNAL = {
    H100: {"3900": "https://www.nvidia.com/en-us/data-center/h100/"},
    MI: {},
}


def _read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


def _text_files(base: pathlib.Path) -> list[pathlib.Path]:
    return sorted(p for p in base.rglob("*") if p.is_file() and p.suffix.lower() in TEXT_SUFFIXES)


def _numbers(text: str) -> list[str]:
    text = re.sub(r"\]\([^)]*\)", "]", text)
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"\[(\d+),\s*(\d+)\]", r"[\1 \2]", text)  # C[255,255] is an index pair, not 255,255
    return [n.replace(",", "") for n in NUMBER.findall(text) if not re.fullmatch(r"[0-9]", n)]


def _result_sections(page: pathlib.Path) -> dict[int, str]:
    """Text of each '### Result k' / '### 结果 k' section without fenced code, up to the next level-3 heading."""
    text = re.sub(r"```.*?```", "", _read(page), flags=re.S)
    parts = re.split(r"^(### .*)$", text, flags=re.M)
    sections = {}
    for head, body in zip(parts[1::2], parts[2::2]):
        m = re.match(r"### (?:Result|结果) (\d+)", head)
        if m:
            sections[int(m.group(1))] = head + body
    return sections


def _section(page: pathlib.Path, heading: str) -> list[str]:
    """Lines of the section with this heading (any level), up to the next heading of the same or a higher level."""
    lines, level, out = _read(page).splitlines(), 0, []
    for line in lines:
        m = re.match(r"^(#+)\s+(.*)$", line)
        if m and level and len(m.group(1)) <= level:
            break
        if level:
            out.append(line)
        elif m and m.group(2).strip() == heading:
            level = len(m.group(1))
    return out


def _results_list(page: pathlib.Path, heading: str) -> list[str]:
    items, started = [], False
    for line in _section(page, heading):
        if re.match(r"^\d+\.\s", line):
            items.append(line)
            started = True
        elif started and line.strip() and not line.startswith((" ", "\t")):
            break
    return items


def _runs(chapter: pathlib.Path) -> dict:
    return json.loads(_read(chapter / "runs" / "runs.json"))


def _result_indexes(chapter: pathlib.Path) -> dict[int, "_Index"]:
    """Evidence index per result: the text files of the run folders runs.json names for it, without raw dumps."""
    folders: dict[int, list[pathlib.Path]] = {}
    for run in _runs(chapter)["runs"]:
        for k in run["results"]:
            folders.setdefault(k, []).append(chapter / "runs" / run["run"])
    return {k: _Index([p for f in fs for p in _text_files(f) if not RAW_DUMPS.search(p.as_posix())])
            for k, fs in folders.items()}


class _Index:
    """Numbers found in a set of files, looked up after rounding to the precision written on the page."""

    def __init__(self, files: list[pathlib.Path]) -> None:
        self.values: set[float] = set()
        for path in files:
            for token in DATA_NUMBER.findall(_read(path)):
                self.values.add(float(token))
        self.rounded: dict[int, set[float]] = {}

    def has(self, token: str) -> bool:
        target = float(token)
        if "e" in token:
            return any(math.isclose(v, target, rel_tol=1e-9) for v in self.values if v < 1e-2)
        decimals = len(token.split(".")[1]) if "." in token else 0
        if decimals not in self.rounded:
            self.rounded[decimals] = {round(v, decimals) for v in self.values}
        return round(target, decimals) in self.rounded[decimals]


class ChapterFileTests(unittest.TestCase):
    """Pages, figures, run folders, scripts and data files."""

    def test_pages_figures_and_run_folders_exist(self) -> None:
        for chapter in CHAPTERS:
            for rel in ("README.md", "README-CN.md", FIGURES[chapter], "runs/runs.json", ".gitattributes", ".gitignore"):
                self.assertTrue((chapter / rel).is_file(), f"missing {chapter.name}/{rel}")
            for run in _runs(chapter)["runs"]:
                folder = chapter / "runs" / run["run"]
                self.assertTrue(folder.is_dir(), f"missing run folder {folder}")
                self.assertTrue(any(p.suffix in (".py", ".sh") for p in folder.iterdir()), f"{folder} has no script")

    def test_scripts_parse(self) -> None:
        count = 0
        for chapter in CHAPTERS:
            for path in sorted((chapter / "runs").rglob("*.py")):
                ast.parse(_read(path), filename=str(path))
                count += 1
        self.assertEqual(count, 55)

    def test_data_files_parse_and_are_not_lfs_pointers(self) -> None:
        for chapter in CHAPTERS:
            for path in _text_files(chapter / "runs"):
                text = _read(path)
                self.assertNotIn("git-lfs.github.com/spec", text, f"{path} is a Git LFS pointer")
                if path.suffix == ".json":
                    json.loads(text)
                elif path.suffix == ".csv":
                    self.assertTrue(list(csv.reader(text.splitlines())), f"{path} is empty")

    def test_page_links_resolve(self) -> None:
        link = re.compile(r"\]\(([^)\s]+)\)|<img\s[^>]*src=\"([^\"]+)\"")
        for chapter in CHAPTERS:
            for page, _, _ in PAGES:
                for m in link.finditer(_read(chapter / page)):
                    target = (m.group(1) or m.group(2)).split("#")[0]
                    if target and not re.match(r"[a-z]+:", target):
                        self.assertTrue((chapter / target).exists(), f"{chapter.name}/{page}: broken link {target}")


class RunningExampleTests(unittest.TestCase):
    """The running examples in the raw outputs."""

    def test_h100_model_output(self) -> None:
        x, w = [1, 2, 3, 4], [10, 20, 30, 40]
        self.assertEqual([a * b + 2 for a, b in zip(x, w)], [12, 42, 92, 162])
        result = json.loads(_read(H100 / "runs/2026-12-02_operator_and_fused_kernel/out/result.json"))
        for stage in ("stage1", "stage3"):
            self.assertEqual([float(v) for v in result[stage]["y"]], [12.0, 42.0, 92.0, 162.0], stage)

    def test_h100_graph_replay_outputs(self) -> None:
        out = H100 / "runs/2026-12-04_graph_replay_and_shapes/out"
        values = _read(out / "04_graph_values.txt")
        for row in ("[[ 12.,  42.,  92., 162.]]", "[[ 52., 122., 212., 322.]]", "[[ 92., 202., 332., 482.]]"):
            self.assertIn(row, values)
        self.assertIn("output with shape [1, 4] doesn't match the broadcast shape [2, 4]", _read(out / "05_graph_rows.txt"))
        self.assertEqual([2 * v + 2 for v in (10, 20, 30, 40)], [22, 42, 62, 82])
        self.assertEqual(_read(out / "07_graph_4rows_then_1row.txt").count("[22., 42., 62., 82.]"), 4)

    def test_mi300x_example_outputs(self) -> None:
        self.assertEqual(32 * (3 + 1) * (5 + 1), 768)
        gemm = MI / "runs/2026-12-07_flydsl_gemm_v0_to_v2"
        self.assertEqual(_read(gemm / "out/ex32.log").splitlines(),
                         ["C[3,5] = 768.0", f"C[0,0] = {32 * 1 * 1}.0  C[31,31] = {32 * 32 * 32}.0", "same as torch: True"])
        line = f"C[3,5] = {192 * 4 * 6}  C[255,255] = {192 * 256 * 256}  same as torch: True"
        self.assertEqual(_read(gemm / "out/ex256.log").count(line), 3)
        self.assertEqual(len(_read(gemm / "example_32x32x32.py").splitlines()), 22)
        linear = MI / "runs/2026-12-08_pytorch_linear_down_to_isa/out"
        self.assertIn("C[3,5] = 768.0", _read(linear / "run32.log"))
        self.assertIn(f"C[3,5] = {8192 * 4 * 6}.0", _read(linear / "run_real.log"))

    def test_mi300x_registers_form_768(self) -> None:
        regs = MI / "runs/2026-12-08_registers_with_rocgdb"
        rows = list(csv.reader(_read(regs / "out_round3/gdb_step_v0.tsv").splitlines(), delimiter="\t"))[1:]
        self.assertEqual(len(rows), 43)
        self.assertIn("a3=384", rows[16][3])
        self.assertIn("a3=768", rows[21][3])
        self.assertEqual(rows[29][0], "30")
        self.assertIn("global_store_dword v0, a3, s[6:7] offset:384", rows[29][2])
        self.assertEqual(rows[29][3], "v0=20 a3=0x44400000")
        self.assertEqual(struct.unpack(">f", bytes.fromhex("44400000"))[0], 768.0)
        self.assertEqual(20 + 384, (3 * 32 + 5) * 4)
        probe = dict(re.findall(r"^\$(\d+) = (\d+)$", _read(regs / "out_round2/gdb_probe.txt"), re.M))
        self.assertEqual([int(probe[str(i)]) for i in range(2, 6)], [96, 192, 288, 384])
        self.assertEqual([int(probe[str(i)]) for i in range(7, 11)], [192, 384, 576, 768])

    def test_mi300x_hipblaslt_counters(self) -> None:
        counters: dict[str, set[float]] = {}
        for path in sorted((MI / "runs/2026-12-08_registers_with_rocgdb/out_round1/counters").glob("*.csv")):
            for row in csv.DictReader(_read(path).splitlines()):
                if "MT16x16x256" in row["Kernel_Name"]:
                    self.assertEqual(int(row["Grid_Size"]) // int(row["Workgroup_Size"]), 4)
                    counters.setdefault(row["Counter_Name"], set()).add(float(row["Counter_Value"]))
        self.assertEqual(counters["SQ_WAVES"], {16.0})
        self.assertEqual(counters["SQ_INSTS_MFMA"], {20.0})


class DerivedFigureTests(unittest.TestCase):
    """Figures the pages derive from run values."""

    def test_h100_bytes_bandwidth_and_ratios(self) -> None:
        n = 8192 * 8192
        self.assertEqual(n, 67_108_864)
        self.assertEqual(16_777_216 * 4, n)  # rows=16777216 of 4 numbers in the 4 December timing runs
        self.assertEqual(3 * n * 4, 805_306_368)
        self.assertEqual(5 * n * 4, 1_342_177_280)
        self.assertEqual(round(805_306_368 / 221.47e-6 / 1e9, 1), 3636.2)
        self.assertEqual(round(3636.2 / 3900 * 100), 93)
        self.assertEqual(round(31368.51 / 231.68), 135)
        self.assertEqual(round(10_664_192 / n * 100, 1), 15.9)
        self.assertEqual(round(0.3851 / 0.2737, 2), 1.41)
        self.assertEqual(round(11.07 / 3.56, 1), 3.1)
        self.assertEqual(round(387.04 / 233.14, 2), 1.66)
        self.assertEqual(round(387.04 / 231.85, 2), 1.67)
        self.assertEqual(round(24.78 / 11.07, 1), 2.2)
        self.assertEqual(round(11.07 / 2.73, 1), 4.1)
        self.assertEqual(round(14.23 / 8.19, 2), 1.74)
        self.assertEqual(round((1_342_177_280 - 805_306_368) / 1_342_177_280 * 100), 40)
        self.assertEqual(round(224.32 + 152.58, 2), 376.9)
        self.assertEqual(65_536 * 128 * 8, n)
        self.assertEqual(65_536 * 128, 8_388_608)
        self.assertEqual(round(0.99 + 1.02, 2), 2.01)
        self.assertEqual(round(388.9 - 16.4, 1), 372.5)
        self.assertEqual(round(53.44 - 5.10, 1), 48.3)
        for nbytes, pairs in BANDWIDTH.items():
            for us, gbs in pairs:
                self.assertEqual(round(nbytes / us / 1000, 1), gbs, f"{nbytes} B in {us} µs")

    def test_h100_reduce_overhead_copy_kernels(self) -> None:
        big = json.loads(_read(H100 / "runs/2026-12-03_cuda_graph_and_torch_compile/out/result_big.json"))
        gpu = [g["dur_us"] for g in big["trace"]["reduce_overhead#3"]["gpu"]]
        self.assertEqual(len(gpu), 5)
        self.assertEqual(round(sum(gpu[:4]), 2), 182.55)
        self.assertEqual(gpu[4], 221.44)

    def test_h100_per_call_times_after_the_first_call(self) -> None:
        per_call: dict[str, list[float]] = {"eager": [], "compile": []}
        for path in sorted((H100 / "runs/2026-12-04_first_call_and_per_call_time/out").glob("*_rows.txt")):
            kind = "compile" if "compile" in path.name else "eager"
            per_call[kind].append(float(re.search(r"之后每次 ([0-9.]+) 微秒", _read(path)).group(1)))
        self.assertEqual((min(per_call["compile"]), max(per_call["compile"])), (153.31, 153.4))
        self.assertEqual((min(per_call["eager"]), max(per_call["eager"])), (368.43, 368.74))

    def test_mi300x_tflops_workgroups_and_shares(self) -> None:
        flops = 2 * 8192 * 9728 * 8192
        for us, tflops in ((1979.8, 659.5), (2068.4, 631.2), (3518.9, 371.0), (2920.4, 447.1), (2064.4, 632.5)):
            self.assertEqual(round(flops / (us * 1e-6) / 1e12, 1), tflops)
        self.assertEqual((32 * 38, 4 * 304, 8 * 38), (1216, 1216, 304))
        self.assertEqual((359_936 // 256, 359_936 % 256, 1024 // 256), (1406, 0, 4))
        self.assertEqual((19 * 16, 19 * 17), (304, 323))
        self.assertEqual(round((910.1 / 537.2 - 1) * 100), 69)
        self.assertEqual(round((1271.6 / 717.9 - 1) * 100), 77)
        self.assertEqual(round((323 / 304 - 1) * 100), 6)
        self.assertEqual(68.0 + 7.0, 75.0)
        self.assertEqual((3 * 32 + 5, 304 + 1), (101, 305))
        # "within 10% of its record": our median against the tutorial's slides/data/bench.txt, in µs
        ours_vs_record = ((8175.4, 8051.1), (3518.9, 3862.7), (2920.4, 2964.9), (2254.6, 2259.1), (1979.8, 2013.1),
                          (2068.4, 2061.2))
        self.assertLess(max(abs(a / b - 1) for a, b in ours_vs_record), 0.10)


class TimeAndCostTests(unittest.TestCase):
    """VM time and cost: runs.json from its power timestamps, and the cost column of both pages."""

    def test_runs_json_from_timestamps(self) -> None:
        for chapter in CHAPTERS:
            doc = _runs(chapter)
            price, total = doc["price_usd_per_hour"], 0
            for run in doc["runs"]:
                seconds = 0
                for seg in run["segments"]:
                    start, end = list(seg.values())
                    delta = datetime.datetime.fromisoformat(end) - datetime.datetime.fromisoformat(start)
                    seconds += int(delta.total_seconds())
                self.assertEqual(run["seconds"], seconds, run["run"])
                self.assertEqual(run["minutes"], round(seconds / 60, 2), run["run"])
                self.assertEqual(run["cost_usd"], round(seconds / 3600 * price, 2), run["run"])
                total += seconds
            self.assertEqual(doc["total_seconds"], total)
            self.assertEqual(doc["total_minutes"], round(total / 60, 2))
            self.assertEqual(doc["total_cost_usd"], round(total / 3600 * price, 2))

    def test_page_cost_columns_match_runs_json(self) -> None:
        for chapter in CHAPTERS:
            doc = _runs(chapter)
            expected = [r["cost_usd"] for r in doc["runs"]] + [doc["total_cost_usd"]]
            for page, _, heading in PAGES:
                rows = [line for line in _section(chapter / page, heading)
                        if line.startswith("|") and not re.match(r"^\|[-| ]+\|$", line)][1:]
                costs = [float(re.search(r"([0-9.]+) (?:USD|美元)", row.split("|")[-2]).group(1)) for row in rows]
                self.assertEqual(costs, expected, f"{chapter.name}/{page}")
                section = "\n".join(_section(chapter / page, heading))
                self.assertIn(str(doc["price_usd_per_hour"]), section)
                if "payg_price_usd_per_hour" in doc:
                    self.assertIn(str(doc["payg_price_usd_per_hour"]), section)
                if chapter is MI:  # the page states the sum of the rounded rows next to the total
                    self.assertEqual(round(sum(expected[:-1]), 2), doc["sum_of_run_costs_usd"])
                    self.assertEqual(doc["sum_of_run_costs_usd"], 22.38)
                    self.assertIn(f"{doc['total_seconds']:,}", section)

    def test_h100_idle_minutes_after_the_cute_run(self) -> None:
        doc = _runs(H100)
        run = next(r for r in doc["runs"] if r["run"] == "2026-12-03_cute_dsl_kernel_shapes")
        dealloc = datetime.datetime.fromisoformat(run["segments"][0]["deallocated_read"])
        done_utc = re.search(r"^STEP done (\d\d:\d\d:\d\d)$",
                             _read(H100 / "runs/2026-12-03_cute_dsl_kernel_shapes/run.log"), re.M).group(1)
        done = datetime.datetime.fromisoformat(f"2026-12-03T{done_utc}+00:00")
        self.assertEqual(done.astimezone(dealloc.tzinfo).strftime("%H:%M:%S"), "16:59:07")
        self.assertEqual(run["last_step_done"], done.astimezone(dealloc.tzinfo).isoformat())
        self.assertEqual(run["minutes_after_last_step"], round((dealloc - done).total_seconds() / 60, 2))
        self.assertEqual(round(run["minutes_after_last_step"], 1), 8.1)


class EvidenceTraceTests(unittest.TestCase):
    """Every number of each Results list is in the run folders of that result, or is a derived figure checked here."""

    def test_results_list_numbers_are_in_their_run_folders(self) -> None:
        for chapter in CHAPTERS:
            index = _result_indexes(chapter)
            for page, heading, _ in PAGES:
                text = _read(chapter / page)
                for link in EXTERNAL[chapter].values():
                    self.assertIn(link, text, f"{chapter.name}/{page} must cite {link}")
                items = _results_list(chapter / page, heading)
                self.assertEqual(len(items), RESULT_COUNT[chapter], f"{chapter.name}/{page} results list")
                for k, item in enumerate(items, 1):
                    missing = [t for t in _numbers(item)
                               if t not in DERIVED[chapter] and t not in EXTERNAL[chapter] and not index[k].has(t)]
                    self.assertEqual(missing, [], f"{chapter.name}/{page} result {k}")

    def test_result_section_numbers_are_in_their_run_folders(self) -> None:
        """A number may also be one that another result quotes and its own run folders hold (a cross-reference)."""
        for chapter in CHAPTERS:
            index = _result_indexes(chapter)
            for page, _, _ in PAGES:
                sections = _result_sections(chapter / page)
                self.assertEqual(sorted(sections), list(range(1, RESULT_COUNT[chapter] + 1)), f"{chapter.name}/{page}")
                quoted = {k: set(_numbers(text)) for k, text in sections.items()}
                for k in sections:
                    missing = sorted(t for t in quoted[k]
                                     if t not in DERIVED[chapter] and t not in EXTERNAL[chapter] and not index[k].has(t)
                                     and not any(j != k and t in quoted[j] and index[j].has(t) for j in sections))
                    self.assertEqual(missing, [], f"{chapter.name}/{page} result {k} section")

    def test_both_languages_carry_the_same_results_numbers(self) -> None:
        for chapter in CHAPTERS:
            en, cn = ([sorted(set(_numbers(item))) for item in _results_list(chapter / page, heading)]
                      for page, heading, _ in PAGES)
            self.assertEqual(en, cn, f"{chapter.name}: Results numbers differ between README.md and README-CN.md")


class PrivacyTests(unittest.TestCase):
    """No subscription path or ID, other GUID, SSH target or Windows path in the chapters. Customer and VM host
    names are checked by a scan outside this repository before each publish, so that this file does not list them."""

    def test_no_private_identifiers(self) -> None:
        patterns = (
            re.compile(r"/subscriptions/[0-9a-f-]+", re.I),
            re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I),
            re.compile(r"\b[\w.-]+@\d{1,3}(?:\.\d{1,3}){3}\b"),
            re.compile(r"\b[A-Za-z]:\\[^\s\"'<>|]+"),
        )
        allowed = {"41de0b98-7b77-4046-8784-05df4768f5a1"}  # a TorchDynamo event id in 03_compile_rows_dynamo.txt
        for chapter in CHAPTERS:
            for path in _text_files(chapter):
                text = _read(path)
                for rx in patterns:
                    hits = sorted(set(rx.findall(text)) - allowed)
                    self.assertEqual(hits, [], f"{path.relative_to(ROOT)}")


if __name__ == "__main__":
    unittest.main()
