"""Standard-library unittest suite for offline contract, patch, and evidence parity.

Runs with `python -m unittest discover -s tests` without pytest, Azure credentials,
GPU hardware, or network access. Also discovered cleanly by `pytest tests -q`.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "scripts"
PATCHES_DIR = ROOT / "patches"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
if str(PATCHES_DIR) not in sys.path:
    sys.path.insert(0, str(PATCHES_DIR))

from job_contract import (  # noqa: E402
    ContractError,
    REQUIRED_SAMPLE_FILES,
    SKU_TO_GPUS_PER_NODE,
    SKU_TO_INSTANCE_TYPE,
    UPSTREAM_COMMIT,
    build_contract,
    validate_config,
    validate_overrides,
)
from preflight import (  # noqa: E402
    build_preflight_report,
    create_upload_snapshot,
    require_upload_tree_unchanged,
    upload_tree_inventory,
    validate_jsonl,
)
from transforms import (  # noqa: E402
    PatchError,
    add_fsdp2_set_guard,
    make_temperature_div_out_of_place,
)


def _valid_config() -> dict:
    return {
        "projectEndpoint": "https://account.services.ai.azure.com/api/projects/project",
        "computeId": (
            "/subscriptions/sub/resourcegroups/rg/providers/"
            "Microsoft.CognitiveServices/accounts/account/computes/cluster"
        ),
        "computeClusterSku": "STANDARD_NC96ADS_A100_V4",
        "uamiId": (
            "/subscriptions/sub/resourcegroups/rg/providers/"
            "Microsoft.ManagedIdentity/userAssignedIdentities/uami"
        ),
        "storageConnectionName": "workspace-storage",
        "modelDatasetUri": (
            "azureml://registries/azure-huggingface/models/qwen--qwen3-14b/versions/2"
        ),
        "environmentImage": "registry.example/verl-rft:cu128-verified",
        "nodeCount": 1,
        "gpusPerNode": 4,
        "codeDatasetName": "verl-retail-code",
        "dataDatasetName": "verl-retail-data",
        "jobPrefix": "verl-retail-grpo",
    }


def _valid_overrides() -> dict:
    return json.loads((ROOT / "configs/verified-overrides.json").read_text(encoding="utf-8"))


def _valid_jsonl_record() -> dict:
    return {
        "data_source": "synthetic_unittest_grader",
        "prompt": [
            {"role": "system", "content": "Use tools when needed."},
            {"role": "user", "content": "Check order TEST-001."},
        ],
        "reward_model": {"ground_truth": "Action: synthetic pass."},
        "extra_info": {"fixture": True},
    }


def _write_synthetic_sample(sample_dir: Path) -> None:
    for rel in REQUIRED_SAMPLE_FILES:
        target = sample_dir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.suffix == ".jsonl":
            target.write_text(json.dumps(_valid_jsonl_record()) + "\n", encoding="utf-8")
        elif target.suffix == ".yaml":
            target.write_text("tools: []\n", encoding="utf-8")
        else:
            target.write_text("# synthetic unittest fixture\n", encoding="utf-8")


class JobContractTests(unittest.TestCase):
    """Offline checks for config validation, SKU mappings, and verified overrides."""

    def test_example_config_passes_placeholder_mode_and_fails_live_mode(self) -> None:
        example = json.loads(
            (ROOT / "configs/foundry-job.example.json").read_text(encoding="utf-8")
        )
        validate_config(example, allow_placeholders=True)
        with self.assertRaisesRegex(ContractError, "placeholder remains"):
            validate_config(example, allow_placeholders=False)

    def test_sku_maps_match_schema_and_build_nc96_contract(self) -> None:
        schema = json.loads(
            (ROOT / "configs/foundry-job.schema.json").read_text(encoding="utf-8")
        )
        self.assertEqual(
            set(schema["properties"]["computeClusterSku"]["enum"]),
            set(SKU_TO_INSTANCE_TYPE),
        )
        self.assertEqual(set(SKU_TO_GPUS_PER_NODE), set(SKU_TO_INSTANCE_TYPE))
        contract = build_contract(
            _valid_config(),
            _valid_overrides(),
            code_uri="azureai://code/1",
            data_uri="azureai://data/1",
            suffix="test01",
        )
        self.assertEqual(contract.resources["instance_type"], "Singularity.NC96ad_A100_v4-n1")
        self.assertEqual(contract.distribution["type"], "Ray")
        self.assertEqual(contract.distribution["port"], 6379)

    def test_rejects_mutable_latest_and_hydra_plus_prefix(self) -> None:
        cfg = _valid_config()
        cfg["environmentImage"] = "registry.example/verl-rft:latest"
        with self.assertRaisesRegex(ContractError, "must not use"):
            validate_config(cfg)

        bad_overrides = _valid_overrides()
        bad_overrides["VERL_EXTRA_OVERRIDES"] = "+actor_rollout_ref.rollout.update_weights_bucket_megabytes=4096"
        with self.assertRaisesRegex(ContractError, "must not start with"):
            validate_overrides(bad_overrides)


class PreflightAndSnapshotTests(unittest.TestCase):
    """Offline checks for JSONL contract, preflight report, and isolated snapshots."""

    def test_preflight_snapshot_and_mutation_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sample = root / "sample"
            _write_synthetic_sample(sample)
            cfg_path = root / "config.json"
            cfg_path.write_text(json.dumps(_valid_config()), encoding="utf-8")
            overrides_path = ROOT / "configs/verified-overrides.json"

            report = build_preflight_report(
                cfg_path, overrides_path, sample, allow_placeholders=False
            )
            self.assertEqual(report["status"], "PREFLIGHT_PASS")
            self.assertEqual(report["sideEffects"], [])
            self.assertEqual(len(report["sample"]["inventory"]), 12)

            snapshot = create_upload_snapshot(sample, root / "snapshot")
            inventory = upload_tree_inventory(snapshot)
            (sample / "data/train.jsonl").write_text("mutated after snapshot\n", encoding="utf-8")
            require_upload_tree_unchanged(snapshot, inventory)

            (snapshot / "code/retail_db.json").write_text("tampered\n", encoding="utf-8")
            with self.assertRaisesRegex(ContractError, "staged upload payload changed"):
                require_upload_tree_unchanged(snapshot, inventory)

    def test_validate_jsonl_rejects_missing_user_message(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.jsonl"
            rec = _valid_jsonl_record()
            rec["prompt"] = [{"role": "system", "content": "Only system."}]
            path.write_text(json.dumps(rec) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ContractError, "no user message"):
                validate_jsonl(path)


class PatchTransformTests(unittest.TestCase):
    """Offline checks for both fail-closed, idempotent source patches."""

    def test_fsdp2_guard_and_temperature_div_idempotency(self) -> None:
        src_fsdp = (
            "def apply_fsdp2(model, config):\n"
            "    fsdp_transformer_layer_cls_to_wrap = model._no_split_modules\n"
            "    assert fsdp_transformer_layer_cls_to_wrap[0] is not None\n"
        )
        once = add_fsdp2_set_guard(src_fsdp)
        self.assertIn("isinstance(fsdp_transformer_layer_cls_to_wrap, set)", once)
        self.assertEqual(add_fsdp2_set_guard(once), once)
        compile(once, "<fsdp2>", "exec")

        src_div = "def f(logits_rmpad, temperature):\n    logits_rmpad.div_(temperature)\n"
        rewritten, changed = make_temperature_div_out_of_place(src_div)
        self.assertEqual(changed, [2])
        self.assertIn("logits_rmpad = logits_rmpad.div(temperature)", rewritten)
        self.assertEqual(make_temperature_div_out_of_place(rewritten), (rewritten, []))
        compile(rewritten, "<dp_actor>", "exec")

        with self.assertRaisesRegex(PatchError, "not a standalone statement"):
            make_temperature_div_out_of_place("x = logits.div_(temperature)\n")


class EvidenceParityTests(unittest.TestCase):
    """Verify structured evidence files match the figures reported in both READMEs."""

    def test_sdk_demo_runs_and_quota_arithmetic(self) -> None:
        demos = [
            json.loads(line)
            for line in (ROOT / "evidence/sdk-demo-runs.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        self.assertEqual([d["sample"] for d in demos], ["hello-world", "quickstart-sft", "rft-with-verl"])
        self.assertTrue(all(d["status"] == "Completed" for d in demos))
        self.assertEqual(demos[0]["duration"], "7m 38s")
        self.assertEqual(demos[1]["duration"], "2h 09m 52s")
        self.assertEqual(demos[2]["duration"], "5h 41m")
        self.assertEqual(demos[2]["trainingLoopDuration"], "5h 29m 38s")
        self.assertEqual(demos[2]["optimizerStepsCompleted"], 14)

        quota = json.loads((ROOT / "evidence/compute-quota.jsonl").read_text(encoding="utf-8"))
        self.assertEqual(quota["region"], "polandcentral")
        self.assertEqual(quota["quotaObservations"]["targetVmFamily"]["limitVcpus"], 100)
        self.assertEqual(quota["quotaObservations"]["targetVmFamily"]["usageVcpus"], 96)
        self.assertEqual(quota["quotaObservations"]["targetVmFamily"]["remainingVcpus"], 4)
        self.assertEqual(quota["quotaObservations"]["regionalDedicated"]["limitVcpus"], 200)
        self.assertEqual(quota["quotaObservations"]["regionalDedicated"]["remainingVcpus"], 104)
        self.assertEqual(quota["nodeCapacityAtObservation"]["effectiveAdditionalNodes"], 0)

    def test_training_metrics_validation_and_input_manifest_parity(self) -> None:
        metrics = [
            json.loads(line)
            for line in (ROOT / "evidence/training-metrics.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        self.assertEqual([row["step"] for row in metrics], list(range(1, 15)))
        steady = [row["perf/time_per_step"] for row in metrics if row["step"] < 14]
        steady_mean = sum(steady) / len(steady)
        spread_pct = (max(steady) - min(steady)) / steady_mean * 100.0
        self.assertEqual(f"{steady_mean:.2f}", "1399.53")
        self.assertEqual(f"{spread_pct:.2f}", "3.34")
        self.assertEqual(f"{metrics[-1]['perf/time_per_step']:.2f}", "1575.99")

        max_imbalance_pct = max(
            row["global_seqlen/minmax_diff"] / row["global_seqlen/mean"] * 100.0
            for row in metrics
        )
        self.assertEqual(f"{max_imbalance_pct:.2f}", "2.27")

        reserved = [row["perf/max_memory_reserved_gb"] for row in metrics]
        self.assertEqual(f"{min(reserved):.1f}", "26.7")
        self.assertEqual(f"{max(reserved):.1f}", "27.8")

        mfu = [row["perf/mfu/actor"] * 100.0 for row in metrics]
        self.assertEqual(f"{min(mfu):.2f}", "6.08")
        self.assertEqual(f"{max(mfu):.2f}", "6.37")

        val = json.loads((ROOT / "evidence/validation-baseline.json").read_text(encoding="utf-8"))
        self.assertEqual([v["afterStep"] for v in val], [0, 5, 10, 14])
        accs = [round(v["metrics"]["val-core/retail_grader/acc/mean@1"], 5) for v in val]
        self.assertEqual(accs, [0.05565, 0.05242, 0.05565, 0.05726])

        inputs = [
            json.loads(line)
            for line in (ROOT / "evidence/input-manifest.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        self.assertEqual(len(inputs), 12)
        by_path = {row["path"]: row for row in inputs}
        self.assertEqual(by_path["data/train.jsonl"]["records"], 270)
        self.assertEqual(by_path["data/validation.jsonl"]["records"], 62)

        image = json.loads((ROOT / "evidence/image-build.json").read_text(encoding="utf-8"))
        self.assertEqual(len(image["layers"]), 4)
        self.assertEqual(image["realNodeGate"]["compiledCuda"], "12.8")
        self.assertEqual(image["realNodeGate"]["driver"], "570.195.03")

        for readme_name in ("README.md", "README-CN.md"):
            text = (ROOT / readme_name).read_text(encoding="utf-8")
            self.assertIn(UPSTREAM_COMMIT, text)
            self.assertIn("1399.53", text)
            self.assertIn("1575.99", text)
            self.assertIn("0.05565", text)
            self.assertIn("0.05726", text)
            self.assertIn("86.9%", text)


if __name__ == "__main__":
    unittest.main()
