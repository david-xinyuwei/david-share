from __future__ import annotations

import csv
import hashlib
import json
import re
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "evidence" / "runs"
EXPECTED_RUNS = {
    "qwen3-32b-h200-trtllm-50rps",
    "qwen3-235b-h100-vllm-50rps",
    "qwen3-235b-h100-vllm-real-workloads",
}
REAL_WORKLOAD_SCENARIOS = {
    "coding-agent-16gpu": {
        "totalGpus": 16,
        "isl": 32000,
        "osl": 500,
        "prefix": 28000,
        "ttftMs": 4000,
        "tpotMs": 50,
        "bestMode": "disagg",
        "tokensPerGpu": 120.15,
        "clusterRequestRate": 3.85,
    },
    "coding-agent-32gpu": {
        "totalGpus": 32,
        "isl": 32000,
        "osl": 500,
        "prefix": 28000,
        "ttftMs": 4000,
        "tpotMs": 50,
        "bestMode": "agg",
        "tokensPerGpu": 99.75,
        "clusterRequestRate": 6.40,
    },
    "chat-16gpu": {
        "totalGpus": 16,
        "isl": 1000,
        "osl": 500,
        "prefix": 0,
        "ttftMs": 500,
        "tpotMs": 50,
        "bestMode": "agg",
        "tokensPerGpu": 570.50,
        "clusterRequestRate": 18.29,
    },
}
FORBIDDEN_PUBLIC_PATTERNS = {
    "private-linux-root": re.compile(r"/root/"),
    "private-windows-profile": re.compile(r"[A-Za-z]:\\Users\\", re.IGNORECASE),
    "private-execution-plane": re.compile(r"(?m)^EXECUTION_PLANE=(?!LINUX_X86_64$).+$"),
    "private-workspace-root": re.compile(r"/remote-workspaces/", re.IGNORECASE),
}
REQUIRED_LOG_LINKS = {
    "evidence/runs/qwen3-32b-h200-trtllm-50rps/logs/01-support.log",
    "evidence/runs/qwen3-32b-h200-trtllm-50rps/logs/02-recommend-plotext6-failure.log",
    "evidence/runs/qwen3-32b-h200-trtllm-50rps/logs/03-recommend-success.log",
    "evidence/runs/qwen3-235b-h100-vllm-50rps/logs/01-two-gpu-infeasible.log",
    "evidence/runs/qwen3-235b-h100-vllm-50rps/logs/02-four-gpu-worker.log",
    "evidence/runs/qwen3-235b-h100-vllm-50rps/logs/04-cpu-memory-profile.log",
    "evidence/runs/qwen3-235b-h100-vllm-real-workloads/logs/coding-agent-16gpu.log",
    "evidence/runs/qwen3-235b-h100-vllm-real-workloads/logs/coding-agent-32gpu.log",
    "evidence/runs/qwen3-235b-h100-vllm-real-workloads/logs/chat-16gpu.log",
}
# Section 4.4 statements that must survive in both READMEs: source symbols read from the
# pinned v0.11.0 tag, the Azure size boundary, and the workload-shape ratio.
MECHANISM_TOKENS = (
    "AnalyticPredictor",
    "_find_best_disagg_under_constraint",
    "_AUTOSCALE_TTFT_CORRECTION_FACTOR",
    "_RATE_MATCHING_PREFILL_DEGRADATION_FACTOR",
    "prefill_latency_correction",
    "_ttft_queuing_factor",
    "_prefill_dispatch_overhead_ms",
    "_match_workers",
    "tokens/s/gpu_cluster",
    "pick_load_match",
    "H100 NVL",
)
RATIO_TOKENS = {"english": "4.75x", "chinese": "4.75 倍"}
WORKLOAD_RATIO = 4.75
# Selected coding-agent 16-GPU Disaggregated row, read back from the Top-1 CSV.
SELECTED_DISAGG_ROW = {
    "(p)workers": "2",
    "(d)workers": "1",
    "(p)bs": "1",
    "(d)bs": "13",
    "(p)parallel": "tp1pp1dp4etp4ep1",
    "(d)parallel": "tp1pp1dp8etp1ep8",
}
# The 32-GPU Disaggregated search returned a 24-GPU replica; 8 GPUs idle, cluster metric
# falls below the per-replica metric. Both READMEs must disclose these numbers.
IDLE_GPU_ARTIFACT_ROW = {
    "scenario": "coding-agent-32gpu",
    "num_total_gpus": 24,
    "tokens/s/gpu": 132.525,
    "tokens/s/gpu_cluster": 99.394,
}
IDLE_GPU_README_TOKENS = ("132.53", "99.39", "7.69")
CODING_AGENT_LOG_TOKENS = (
    "Experiment agg completed with 211 results.",
    "Experiment disagg completed with 35 results.",
    "(moe_intermediate_size=1536 / moe_tp_size=8) % weight_block_size=128 != 0",
)
RETIRED_CHINESE_PHRASES = {
    "拟议",
    "尚未实现",
    "计划中",
    "服务形态",
    "工作负载形态",
    "性能画像",
    "输入契约",
    "工作负载契约",
    "平台契约",
    "拒绍",
    "脘敏",
    "OSS 模型",
    "open-weight 模型",
    "平台合同",
    "模型合同",
    "Workload 合同",
    "主要 sizing engine",
    "开源结合",
    "拟议结合层",
    "独立 adapter",
    "benchmark calibration service",
    "CLI thin runner",
    "workload point",
    "cache profile",
    "Support matrix 按版本",
    "Known Issues",
    "Search、generator 与 runtime",
    "CPU-offline predictions",
    "容量规划 runner",
    "Workload buckets",
    "backend matrix",
    "policy candidates",
    "物理 benchmark",
    "输入合同下",
    "模型 metadata",
    "所有合同的不可变副本",
    "通用 runner",
    "固定 workload",
    "示例 workload",
    "人为设定的 workload",
    "在 benchmark 前",
    "workload 合同",
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def first_row(path: Path) -> dict[str, str]:
    with path.open(encoding="utf-8", newline="") as handle:
        return next(csv.DictReader(handle))


def all_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def load_manifest(path: Path) -> dict[str, Any]:
    manifest = json.loads(path.read_text(encoding="utf-8"))
    require(manifest["schemaVersion"] == "1.0", f"Unsupported manifest schema: {path}")
    require(manifest["evidenceClass"] == "CPU_OFFLINE_PREDICTION", f"Wrong evidence class: {path}")
    require(manifest["tool"]["version"] == "0.11.0", f"Wrong tool version: {path}")
    require(manifest["publicationBoundary"]["physicalGpuBenchmark"] == "NOT_RUN", f"GPU boundary missing: {path}")
    return manifest


def validate_manifest_files(run_root: Path, manifest: dict[str, Any]) -> None:
    paths: set[str] = set()
    for entry in manifest["files"]:
        relative = entry["path"]
        require(relative not in paths, f"Duplicate manifest path: {relative}")
        paths.add(relative)
        target = (run_root / relative).resolve()
        require(target.is_relative_to(run_root.resolve()), f"Evidence path escapes run root: {relative}")
        require(target.is_file(), f"Missing evidence file: {relative}")
        require(target.stat().st_size == entry["bytes"], f"Byte-count mismatch: {relative}")
        require(sha256(target) == entry["sha256"], f"SHA-256 mismatch: {relative}")
        require(len(entry["sourceSha256"]) == 64, f"Source SHA-256 missing: {relative}")


def validate_log_exit(run_root: Path, relative: str, expected: int) -> None:
    text = (run_root / relative).read_text(encoding="utf-8")
    matches = re.findall(r"(?m)^EXIT_CODE=(\d+)$", text)
    require(matches == [str(expected)], f"Unexpected EXIT_CODE markers in {relative}: {matches}")


def validate_qwen32(run_root: Path, manifest: dict[str, Any]) -> None:
    require([stage["status"] for stage in manifest["stages"]] == ["PASS", "FAIL", "PASS", "PASS"], "Qwen3-32B stage sequence drift")
    require(manifest["stages"][1]["classification"] == "ENVIRONMENT", "Initial failure classification drift")
    validate_log_exit(run_root, "logs/01-support.log", 0)
    validate_log_exit(run_root, "logs/02-recommend-plotext6-failure.log", 1)
    validate_log_exit(run_root, "logs/03-recommend-success.log", 0)
    failure = (run_root / "logs/02-recommend-plotext6-failure.log").read_text(encoding="utf-8")
    require("AttributeError: module 'plotext' has no attribute 'plot_size'" in failure, "Expected plotext failure missing")
    success = (run_root / "logs/03-recommend-success.log").read_text(encoding="utf-8")
    require("agg GPUs needed: 32 (replicas: 32)" in success, "32-GPU result missing from log")
    require("disagg GPUs needed: 34 (replicas: 17)" in success, "34-GPU result missing from log")
    agg = first_row(run_root / "results" / "agg" / "best_config_topn.csv")
    disagg = first_row(run_root / "results" / "disagg" / "best_config_topn.csv")
    require(int(agg["replicas_needed"]) * int(agg["num_total_gpus"]) == 32, "Qwen3-32B Aggregated arithmetic failed")
    require(int(disagg["replicas_needed"]) * int(disagg["num_total_gpus"]) == 34, "Qwen3-32B Disaggregated arithmetic failed")
    for row in (agg, disagg):
        require(float(row["request_rate"]) * int(row["replicas_needed"]) >= 50, "Qwen3-32B request-rate target failed")
        require(float(row["ttft"]) <= 2000, "Qwen3-32B TTFT target failed")
        require(float(row["tpot"]) <= 30, "Qwen3-32B TPOT target failed")


def validate_qwen235(run_root: Path, manifest: dict[str, Any]) -> None:
    require(manifest["stages"][0]["expectedForBoundaryStudy"] is True, "Two-GPU boundary flag missing")
    validate_log_exit(run_root, "logs/01-two-gpu-infeasible.log", 1)
    validate_log_exit(run_root, "logs/02-four-gpu-worker.log", 0)
    validate_log_exit(run_root, "logs/04-cpu-memory-profile.log", 0)
    two_gpu = (run_root / "logs/01-two-gpu-infeasible.log").read_text(encoding="utf-8")
    require("model does not fit in GPU memory" in two_gpu, "Two-GPU infeasibility evidence missing")
    worker = first_row(run_root / "results" / "worker-4g" / "agg" / "best_config_topn.csv")
    require(int(worker["num_total_gpus"]) == 4, "Four-GPU worker size drift")
    require(worker["parallel"] == "tp4pp1dp1etp4ep1", "Four-GPU worker topology drift")
    profile = (run_root / "logs/04-cpu-memory-profile.log").read_text(encoding="utf-8")
    require("Maximum resident set size (kbytes): 496100" in profile, "CPU memory evidence missing")


def validate_real_workloads(run_root: Path, manifest: dict[str, Any]) -> None:
    require(
        manifest["publicationBoundary"]["aiperfExecuted"] is False,
        "Real-workload manifest must state that AIPerf was not executed",
    )
    require(
        manifest["publicationBoundary"]["gpuUsed"] is False,
        "Real-workload manifest must state that no GPU was used",
    )
    stage_ids = {stage["id"] for stage in manifest["stages"]}
    require(stage_ids == set(REAL_WORKLOAD_SCENARIOS), f"Real-workload stage set drift: {sorted(stage_ids)}")

    for stage in manifest["stages"]:
        expected = REAL_WORKLOAD_SCENARIOS[stage["id"]]
        workload = stage["workload"]
        for key in ("totalGpus", "isl", "osl", "ttftLimitMs", "tpotLimitMs"):
            manifest_key = {"ttftLimitMs": "ttftLimitMs", "tpotLimitMs": "tpotLimitMs"}.get(key, key)
            expected_key = {"ttftLimitMs": "ttftMs", "tpotLimitMs": "tpotMs"}.get(key, key)
            require(
                workload[manifest_key] == expected[expected_key],
                f"{stage['id']} workload {key} drift",
            )
        require(
            workload["prefixCacheTokens"] == expected["prefix"],
            f"{stage['id']} prefix-cache drift",
        )
        require(workload["strictSla"] is True, f"{stage['id']} must use --strict-sla")
        require("--strict-sla" in stage["command"], f"{stage['id']} command missing --strict-sla")
        validate_log_exit(run_root, stage["log"], 0)

    for scenario, expected in REAL_WORKLOAD_SCENARIOS.items():
        row = first_row(run_root / "results" / scenario / expected["bestMode"] / "best_config_topn.csv")
        gpus_per_replica = int(row["num_total_gpus"])
        require(
            expected["totalGpus"] % gpus_per_replica == 0,
            f"{scenario} replica size {gpus_per_replica} does not divide the {expected['totalGpus']}-GPU budget",
        )
        replicas = expected["totalGpus"] // gpus_per_replica
        require(
            abs(float(row["tokens/s/gpu"]) - expected["tokensPerGpu"]) < 0.01,
            f"{scenario} tokens/s/gpu drift",
        )
        require(
            abs(float(row["request_rate"]) * replicas - expected["clusterRequestRate"]) < 0.01,
            f"{scenario} cluster request-rate arithmetic failed",
        )
        require(float(row["ttft"]) <= expected["ttftMs"], f"{scenario} TTFT exceeds its SLA")
        require(float(row["tpot"]) <= expected["tpotMs"], f"{scenario} TPOT exceeds its SLA")

    chat = first_row(run_root / "results" / "chat-16gpu" / "agg" / "best_config_topn.csv")
    coding = first_row(run_root / "results" / "coding-agent-16gpu" / "disagg" / "best_config_topn.csv")
    ratio = float(chat["tokens/s/gpu"]) / float(coding["tokens/s/gpu"])
    require(abs(ratio - WORKLOAD_RATIO) < 0.005, f"Workload-shape ratio drift: {ratio:.4f} (README states {WORKLOAD_RATIO}x)")
    for field, expected_value in SELECTED_DISAGG_ROW.items():
        require(
            coding[field] == expected_value,
            f"coding-agent-16gpu selected layout drift: {field}={coding[field]!r}, expected {expected_value!r}",
        )
    require(
        abs(float(coding["ttft"]) + float(coding["tpot"]) * 499 - float(coding["request_latency"])) < 0.01,
        "coding-agent-16gpu request-latency identity ttft + tpot x (osl - 1) failed",
    )

    coding_log = (run_root / "logs/coding-agent-16gpu.log").read_text(encoding="utf-8")
    for token in CODING_AGENT_LOG_TOKENS:
        require(token in coding_log, f"coding-agent-16gpu log token missing: {token}")
    require("Perf-DB version: 0.24.0" in coding_log, "vLLM search version warning missing")

    # Idle-GPU arithmetic: tokens/s/gpu_cluster must equal tokens/s/gpu scaled by the GPUs
    # a whole number of replicas can actually occupy inside the budget.
    artifact_seen = False
    for scenario, expected in REAL_WORKLOAD_SCENARIOS.items():
        budget = expected["totalGpus"]
        for mode in ("agg", "disagg"):
            for index, row in enumerate(all_rows(run_root / "results" / scenario / mode / "best_config_topn.csv"), 1):
                replica = int(row["num_total_gpus"])
                used = (budget // replica) * replica
                expected_cluster = float(row["tokens/s/gpu"]) * used / budget
                require(
                    abs(float(row["tokens/s/gpu_cluster"]) - expected_cluster) < 0.01,
                    f"{scenario} {mode} row {index}: tokens/s/gpu_cluster {row['tokens/s/gpu_cluster']} "
                    f"does not equal tokens/s/gpu x {used}/{budget}",
                )
                if (
                    scenario == IDLE_GPU_ARTIFACT_ROW["scenario"]
                    and mode == "disagg"
                    and replica == IDLE_GPU_ARTIFACT_ROW["num_total_gpus"]
                ):
                    require(
                        abs(float(row["tokens/s/gpu"]) - IDLE_GPU_ARTIFACT_ROW["tokens/s/gpu"]) < 0.01
                        and abs(float(row["tokens/s/gpu_cluster"]) - IDLE_GPU_ARTIFACT_ROW["tokens/s/gpu_cluster"]) < 0.01,
                        f"{scenario} 24-GPU replica row drifted from the disclosed 132.53 / 99.39 values",
                    )
                    artifact_seen = True
    require(artifact_seen, "coding-agent-32gpu disagg CSV no longer contains the 24-GPU replica row the README discusses")
    require(
        "Defaulting to backend version from dynamo 1.2.0: (vllm)0.20.1" in coding_log,
        "vLLM generated-config version warning missing",
    )


def validate_public_boundary() -> None:
    suffixes = {".json", ".log", ".csv", ".yaml", ".yml", ".md", ".txt"}
    for path in RUNS.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in suffixes:
            continue
        text = path.read_text(encoding="utf-8")
        for rule_id, pattern in FORBIDDEN_PUBLIC_PATTERNS.items():
            require(not pattern.search(text), f"{rule_id} found in {path.relative_to(ROOT)}")


def command_blocks(text: str) -> list[str]:
    return re.findall(r"```(?:bash|powershell)\n(.*?)\n```", text.replace("\r\n", "\n"), re.DOTALL)


def _repo_root() -> Path:
    for parent in ROOT.parents:
        if (parent / ".git").exists() or (parent / "LICENSE").is_file():
            return parent.resolve()
    return ROOT.parents[min(2, len(ROOT.parents) - 1)].resolve()


def validate_readme_links(path: Path, text: str) -> None:
    repo_root = _repo_root()
    for target in re.findall(r"\]\(([^)]+)\)", text):
        if target.startswith(("http://", "https://", "#")):
            continue
        resolved = (path.parent / target).resolve()
        require(resolved.is_relative_to(repo_root), f"README link escapes repository: {target}")
        require(resolved.exists(), f"Broken README link in {path.name}: {target}")


def validate_readmes() -> None:
    english_path = ROOT / "README.md"
    chinese_path = ROOT / "README-CN.md"
    english = english_path.read_text(encoding="utf-8")
    chinese = chinese_path.read_text(encoding="utf-8")
    require(english.startswith("# OSS Model Capacity Planning on Azure ND/NC H100\n"), "English H1 drifted")
    require(chinese.startswith("# Azure ND/NC H100 上的开源与开放权重模型容量规划\n"), "Chinese H1 drifted")
    require("## 5. Reproduce the complete CPU-offline run" in english, "Detailed English walkthrough missing")
    require("## 5. 完整复现一次 CPU 离线预测" in chinese, "Detailed Chinese walkthrough missing")
    english_blocks = command_blocks(english)
    readme_line = f"README_VALIDATION=PASS LOG_LINKS={len(REQUIRED_LOG_LINKS)} COMMAND_BLOCKS={len(english_blocks)}"
    for token in (
        "requirements-repro.txt",
        "aiconfigurator cli support",
        "aiconfigurator cli recommend",
        "aiconfigurator cli default",
        "AttributeError: module 'plotext' has no attribute 'plot_size'",
        "agg GPUs needed: 32 (replicas: 32)",
        "disagg GPUs needed: 34 (replicas: 17)",
        readme_line,
        "EVIDENCE_VALIDATION=PASS RUNS=3 PUBLIC_BOUNDARY=PASS",
        *MECHANISM_TOKENS,
        *IDLE_GPU_README_TOKENS,
        SELECTED_DISAGG_ROW["(p)parallel"],
        SELECTED_DISAGG_ROW["(d)parallel"],
    ):
        require(token in english, f"English walkthrough token missing: {token}")
        require(token in chinese, f"Chinese walkthrough token missing: {token}")
    require(RATIO_TOKENS["english"] in english, f"English walkthrough token missing: {RATIO_TOKENS['english']}")
    require(RATIO_TOKENS["chinese"] in chinese, f"Chinese walkthrough token missing: {RATIO_TOKENS['chinese']}")
    require("4.8x" not in english and "4.8 倍" not in chinese, "Retired rounded ratio 4.8 found in a README")
    for link in REQUIRED_LOG_LINKS:
        require(link in english, f"English full-log link missing: {link}")
        require(link in chinese, f"Chinese full-log link missing: {link}")
    require(english_blocks == command_blocks(chinese), "Bilingual Bash/PowerShell command blocks drifted")
    for phrase in RETIRED_CHINESE_PHRASES:
        require(phrase not in chinese, f"Retired Chinese phrase found: {phrase}")
    validate_readme_links(english_path, english)
    validate_readme_links(chinese_path, chinese)
    print(readme_line)


def main() -> None:
    manifests = sorted(RUNS.glob("*/run-manifest.json"))
    require({path.parent.name for path in manifests} == EXPECTED_RUNS, "Run-manifest set mismatch")
    for path in manifests:
        manifest = load_manifest(path)
        run_root = path.parent
        require(manifest["runId"] == run_root.name, f"Run ID/path mismatch: {path}")
        validate_manifest_files(run_root, manifest)
        if manifest["runId"] == "qwen3-32b-h200-trtllm-50rps":
            validate_qwen32(run_root, manifest)
        elif manifest["runId"] == "qwen3-235b-h100-vllm-50rps":
            validate_qwen235(run_root, manifest)
        else:
            validate_real_workloads(run_root, manifest)
        print(f"RUN {manifest['runId']} PASS files={len(manifest['files'])}")
    validate_public_boundary()
    validate_readmes()
    print(f"EVIDENCE_VALIDATION=PASS RUNS={len(EXPECTED_RUNS)} PUBLIC_BOUNDARY=PASS")


if __name__ == "__main__":
    main()