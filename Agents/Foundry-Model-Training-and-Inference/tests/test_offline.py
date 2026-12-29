"""Offline tests of the deployment scripts' own logic. No Azure sign-in, no network, no cost.

    python -m unittest discover -s tests -v

They cover the decisions the scripts make from service responses: which training jobs have a deployable adapter,
which project models named with --adapter-model are deployed, how adapter deployments are named, how the saved
checkpoint and the metrics of a Programmed Training session are read, how held-out answers are scored, how a
run is recorded, how a list that continues on further pages is read, what a deployment template fixes, how the
figures of a template comparison are computed, and when the comparison stops before it creates anything; and, for
the speed-lever scripts of result 6, their own offline checks and the figures the README takes from their results;
and, for the bring-your-own-weights scripts of result 7, their settings, the merge check and the published results;
and, for the download check of result 8, which models it checks, the requests it sends, that a returned credential is
not kept, and its published result. They do not call Azure; `infra/verify.py` is the check of a real deployment.
"""
import argparse
import ast
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "infra"))

import compare_templates as ct  # noqa: E402
import foundry as f  # noqa: E402
import verify  # noqa: E402

BASE_V3 = f.BASE_MODEL_FAMILY + "3"


def job(job_id, status="succeeded", source=None, created=100, **extra):
    return {"id": job_id, "status": status, "created_at": created, "training_file": "file-train",
            "metadata": {"deployment_options": [
                {"format": "ManagedCompute", "base_model_asset_id": BASE_V3, "source_model_id": source},
                {"format": "Fireworks", "source_model_id": None}]}, **extra}


def model(name, base=BASE_V3, weight="LoRA"):
    return {"id": f"azureai://accounts/a/projects/p/models/{name}/versions/1", "name": name, "weightType": weight,
            "derivedModelInformation": {"baseModel": base}}


class DeployableAdapters(unittest.TestCase):
    def test_job_without_registered_adapter_is_not_deployable(self):
        """A job can succeed without registering an adapter in the project: its source_model_id stays empty."""
        self.assertEqual(f.deployable_adapters([job("ftjob-1", source=None, suffix="gsm8k")], [], "t"), [])

    def test_registered_adapter_is_found_through_the_job(self):
        m = model("model_ab-final")
        got = f.deployable_adapters([job("ftjob-1", source=m["id"], display_name="gsm8k")], [m], "qwen38-lora")
        self.assertEqual([(a["name"], a["sourceModelId"], a["baseModel"]) for a in got], [("qwen38-lora-gsm8k", m["id"], BASE_V3)])

    def test_job_pointing_to_a_model_missing_from_the_project_is_skipped(self):
        self.assertEqual(f.deployable_adapters([job("ftjob-1", source="azureai://accounts/a/projects/p/models/x/versions/1")], [], "t"), [])

    def test_running_and_failed_jobs_are_skipped(self):
        m = model("m1")
        jobs = [job("ftjob-1", status="running", source=m["id"]), job("ftjob-2", status="failed", source=m["id"])]
        self.assertEqual(f.deployable_adapters(jobs, [m], "t"), [])

    def test_newest_job_wins_for_one_name(self):
        old, new = model("old"), model("new")
        jobs = [job("ftjob-1", source=old["id"], created=1, suffix="gsm8k"), job("ftjob-2", source=new["id"], created=2, suffix="gsm8k")]
        got = f.deployable_adapters(jobs, [old, new], "t")
        self.assertEqual([a["sourceModelId"] for a in got], [new["id"]])

    def test_adapter_of_another_base_model_is_excluded(self):
        other = model("other", base="azureml://registries/azure-huggingface/models/qwen--qwen3.6-35b-a3b/versions/2")
        self.assertEqual(f.deployable_adapters([job("ftjob-1", source=other["id"])], [other], "t"), [])

    def test_at_most_eight_adapters_per_target(self):
        models = [model(f"m{i}") for i in range(10)]
        jobs = [job(f"ftjob-{i}", source=models[i]["id"], created=i, suffix=f"s{i}") for i in range(10)]
        self.assertEqual(len(f.deployable_adapters(jobs, models, "t")), f.MAX_ADAPTERS_PER_TARGET)


class AdapterNames(unittest.TestCase):
    def test_portal_display_name_is_preferred_over_suffix(self):
        self.assertEqual(f.adapter_name("qwen38-lora", {"id": "ftjob-1", "display_name": "support", "suffix": "x"}), "qwen38-lora-support")

    def test_characters_outside_the_allowed_set_are_replaced(self):
        self.assertEqual(f.adapter_name("t", {"id": "ftjob-1", "suffix": "my adapter/v2!"}), "t-my-adapter-v2")

    def test_name_falls_back_to_the_job_id_and_fits_64_characters(self):
        self.assertEqual(f.adapter_name("t", {"id": "ftjob-0123456789abcdef"}), "t-89abcdef")
        long = f.adapter_name("t", {"id": "ftjob-1", "suffix": "x" * 100})
        self.assertLessEqual(len(long), 64)
        self.assertRegex(long, r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


class NamedAdapters(unittest.TestCase):
    """--adapter-model: a LoRA model of the project that no training job points to, such as a Programmed Training checkpoint."""

    def test_named_model_is_deployed_under_its_label(self):
        m = model("model_ab12-final")
        got = f.adapters_to_deploy([], [m], "qwen38-lora", ["model_ab12-final=gsm8k-pt"])
        self.assertEqual([(a["name"], a["sourceModelId"], a["baseModel"], a["job"]) for a in got],
                         [("qwen38-lora-gsm8k-pt", m["id"], BASE_V3, None)])

    def test_label_defaults_to_the_model_name(self):
        got = f.named_adapters(["model_ab12-final"], [model("model_ab12-final")], "t")
        self.assertEqual([a["name"] for a in got], ["t-ab12-final"])

    def test_unknown_model_and_full_weights_stop(self):
        with self.assertRaisesRegex(f.Stop, "no LoRA model with this name"):
            f.named_adapters(["model_missing"], [model("model_ab12-final")], "t")
        with self.assertRaisesRegex(f.Stop, "no LoRA model with this name"):
            f.named_adapters(["full"], [model("full", weight="FullWeight")], "t")

    def test_model_of_another_base_model_stops(self):
        other = model("other", base="azureml://registries/azure-huggingface/models/qwen--qwen3.6-35b-a3b/versions/2")
        with self.assertRaisesRegex(f.Stop, "not on qwen3.8-27b"):
            f.named_adapters(["other"], [other], "t")

    def test_named_adapters_come_before_the_adapters_of_jobs(self):
        from_job, saved = model("model_job-final"), model("model_ab12-final")
        jobs = [job("ftjob-1", source=from_job["id"], display_name="gsm8k")]
        got = f.adapters_to_deploy(jobs, [from_job, saved], "t", ["model_ab12-final=gsm8k-pt"])
        self.assertEqual([a["name"] for a in got], ["t-gsm8k-pt", "t-gsm8k"])

    def test_model_named_on_the_command_line_is_listed_once(self):
        m = model("model_job-final")
        got = f.adapters_to_deploy([job("ftjob-1", source=m["id"], display_name="gsm8k")], [m], "t", ["model_job-final=other"])
        self.assertEqual([a["name"] for a in got], ["t-other"])

    def test_two_adapters_with_one_deployment_name_stop(self):
        from_job, saved = model("model_job-final"), model("model_ab12-final")
        jobs = [job("ftjob-1", source=from_job["id"], display_name="gsm8k")]
        with self.assertRaisesRegex(f.Stop, "Two adapters would get the deployment name t-gsm8k"):
            f.adapters_to_deploy(jobs, [from_job, saved], "t", ["model_ab12-final=gsm8k"])


class Sessions(unittest.TestCase):
    """What training/programmed_training_sft.py reads after its session: the saved checkpoint and the metrics file."""

    def test_final_checkpoint_of_the_session_is_found_by_its_tag(self):
        def tagged(name, session):
            return {**model(name), "tags": {"session": session}}
        models = [tagged("model_ab12-28", "session_ab12"), tagged("model_ab12-final", "session_ab12"),
                  tagged("model_cd34-final", "session_cd34")]
        self.assertEqual(f.session_adapter(models, "session_ab12")["name"], "model_ab12-final")
        self.assertIsNone(f.session_adapter(models, "session_ef56"))
        self.assertIsNone(f.session_adapter([model("model_ab12-final")], "session_ab12"))  # no tag: not this session's model

    def test_summary_counts_steps_tokens_and_validation_passes(self):
        rows = [{"step": 0, "train_mean_nll": 0.9, "num_tokens": 100, "test/nll": 0.91},
                {"step": 1, "train_mean_nll": 0.5, "num_tokens": 120},
                {"step": 1, "test/nll": 0.42}]
        self.assertEqual(f.session_summary(rows),
                         {"steps": 2, "trainingTokens": 220, "trainingLoss": [0.9, 0.5], "validationLoss": [0.91, 0.42]})


class Scoring(unittest.TestCase):
    def test_marker_wins_over_later_numbers(self):
        self.assertEqual(verify.final_number("162*2=324\n#### 324\nThe answer is: 324"), (324.0, True))

    def test_last_number_is_used_without_marker(self):
        self.assertEqual(verify.final_number("Tom has **8** apples."), (8.0, False))
        self.assertEqual(verify.final_number("It costs $12,000 in total."), (12000.0, False))

    def test_last_number_scorer_misses_a_right_answer_followed_by_another_number(self):
        """The known limit of this scorer: 'It will take 8 days ... into 16 amoebae' is right, but the last number is 16."""
        row = verify.score_row("... after 8 days.\n#### 8!!!", "It will take **8** days for one amoeba to divide into 16 amoebae.")
        self.assertEqual((row["gold"], row["predicted"], row["correct"]), (8.0, 16.0, False))

    def test_reference_format_of_the_sample_data(self):
        row = verify.score_row("Natalia sold 48+24 = <<48+24=72>>72 clips altogether.\n#### 72!!!", "48/2=24\n48+24=72\n#### 72")
        self.assertTrue(row["correct"] and row["marker"])

    def test_no_number_is_not_correct(self):
        self.assertFalse(verify.score_row("#### 5!!!", "I cannot tell.")["correct"])


class Receipts(unittest.TestCase):
    def test_receipt_is_pass_only_when_every_step_passed(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = f.Receipt(Path(tmp) / "r.json")
            r.add("1 Preflight", "PASS")
            r.add("4 Trained adapter", "INFO", "none yet")
            self.assertEqual(r.close(), "PASS")
            r.add("5 Target deployment", "FAIL", "quota")
            self.assertEqual(r.close(), "FAIL")
            doc = json.loads((Path(tmp) / "r.json").read_text(encoding="utf-8"))
            self.assertEqual([s["status"] for s in doc["steps"]], ["PASS", "INFO", "FAIL"])

    def test_empty_receipt_is_not_a_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(f.Receipt(Path(tmp) / "r.json").close(), "FAIL")


class Endpoints(unittest.TestCase):
    def setUp(self):
        self.sol = f.Solution("sub", "rg", "acct", "proj", "eastus2", "https://acct.example.invalid/api/projects/proj/", "qwen38-lora")

    def test_chat_route_is_on_the_account_endpoint(self):
        self.assertEqual(self.sol.chat_url, "https://acct.example.invalid/openai/v1/chat/completions")
        self.assertEqual(self.sol.openai, "https://acct.example.invalid/api/projects/proj/openai/v1")

    def test_arm_urls_use_the_tested_api_versions(self):
        self.assertTrue(self.sol.target_url().endswith("/accounts/acct/managedComputeDeployments/qwen38-lora?api-version=2026-11-01"))
        self.assertTrue(self.sol.adapter_url("a1").endswith("/accounts/acct/adapterDeployments/a1?api-version=2026-09-15-preview"))
        self.assertTrue(self.sol.target_url(collection=True).endswith("/managedComputeDeployments?api-version=2026-11-01"))

    def test_source_model_id_reads_the_managed_compute_option(self):
        self.assertEqual(f.source_model_id(job("j", source="azureai://x")), "azureai://x")
        self.assertIsNone(f.source_model_id({"id": "j", "metadata": {}}))

    def test_list_is_read_past_an_empty_first_page(self):
        # seen on 24 November 2026: the accounts of a resource group came on the second page, after an empty first one
        first, second = "https://arm.example.invalid/accounts", "https://arm.example.invalid/accounts?page=2"
        pages = {first: {"value": [], "nextLink": second}, second: {"value": [{"name": "ftlora-x"}]}}
        with mock.patch.object(f, "http", side_effect=lambda method, url, **kw: (200, {}, pages[url])):
            self.assertEqual(f.list_all(first), (200, [{"name": "ftlora-x"}]))


def template(name, accelerator="A100_80GB", gpus=1, speculative=None, lora=False, image="hf-vllm-v0-33-0-nvidia"):
    """A deployment-template record with the fields compare_templates.py reads."""
    env, rows = {"AZ_VLLM_MAX_MODEL_LEN": "262144"}, "| **Best for** | Long-context chat |\n"
    if speculative:
        env["AZ_VLLM_SPECULATIVE_CONFIG"] = json.dumps(speculative)
        rows += "| **Speculative decoding** | Multi-token prediction with up to 1 draft token per step |\n"
    return {"name": name, "version": "20", "environmentVariables": env, "lora": {"enabled": lora},
            "environmentId": f"azureml://registries/azure-huggingface/environments/{image}/versions/1",
            "acceleratorMaps": [{"acceleratorType": accelerator, "numberOfAcceleratorsPerModelInstance": gpus}],
            "description": "**vLLM on one GPU**\n\n| | |\n|---|---|\n" + rows}


def request(rate, prompt="zh_explain", http=200, first=1.0):
    return {"http": http, "prompt": prompt, "tokensPerSecond": rate if http == 200 else None,
            "firstTokenSeconds": first if http == 200 else None}


class Templates(unittest.TestCase):
    def test_speculative_decoding_is_read_from_the_template(self):
        facts = ct.template_facts(template("m--256k-nvidia-a100", speculative={"method": "mtp", "num_speculative_tokens": 1}))
        self.assertEqual(facts["speculative"], {"method": "mtp", "num_speculative_tokens": 1})
        self.assertEqual((facts["gpusPerInstance"], facts["accelerator"], facts["contextTokens"]), (1, "A100_80GB", 262144))
        self.assertEqual(facts["runtimeImage"], "hf-vllm-v0-33-0-nvidia")
        self.assertEqual(facts["speculativeCardRow"], "Multi-token prediction with up to 1 draft token per step")
        self.assertFalse(facts["lora"])

    def test_template_without_the_setting_has_none(self):
        facts = ct.template_facts(template("m--lora-256k-nvidia-2xh100", "H100_80GB", 2, lora=True, image="hf-vllm-v0-29-0-nvidia"))
        self.assertIsNone(facts["speculative"])
        self.assertIsNone(facts["speculativeCardRow"])
        self.assertTrue(facts["lora"])
        self.assertEqual(ct.speculative_text(facts["speculative"]), "none")

    def test_setting_is_printed_as_method_and_draft_tokens(self):
        self.assertEqual(ct.speculative_text({"method": "mtp", "num_speculative_tokens": 1}), "mtp, 1 draft token")
        self.assertEqual(ct.speculative_text({"method": "mtp", "num_speculative_tokens": 2}), "mtp, 2 draft tokens")
        self.assertEqual(ct.speculative_text({"method": "dspark"}), "dspark")

    def test_templates_of_a_model_come_from_its_version_record(self):
        ref = "azureml://registries/azure-huggingface/deploymenttemplates/{}/{}"
        record = {"properties": {"allowedDeploymentTemplates": [{"assetId": ref.format("m--256k-nvidia-h100", "labels/latest")},
                                                                {"assetId": ref.format("m--256k-nvidia-a100", "labels/latest")}],
                                 "defaultDeploymentTemplate": {"assetId": ref.format("m--256k-nvidia-a100", "versions/20")}}}
        self.assertEqual(ct.template_names(record), ["m--256k-nvidia-a100", "m--256k-nvidia-h100"])
        self.assertEqual(ct.template_names({"properties": {}}), [])

    def test_deployment_is_named_after_the_last_part_of_the_template(self):
        self.assertEqual(ct.deployment_name("qwen--qwen3-8-27b--256k-nvidia-a100"), "cmp-256k-nvidia-a100")
        self.assertEqual(ct.deployment_name("m--64k_amd.mi300x"), "cmp-64k-amd-mi300x")
        self.assertLessEqual(len(ct.deployment_name("m--" + "x" * 90)), 64)


class Comparison(unittest.TestCase):
    def test_summary_takes_medians_and_leaves_failed_requests_out(self):
        single = [request(47.4), request(47.5), request(47.4), request(49.4, "en_explain"), request(24.1, "en_explain"),
                  request(49.3, "en_explain"), request(50.4, "en_code", first=3.0), request(50.5, "en_code"), request(0, "en_code", http=500)]
        rounds = [[request(42.5)] * 8, [request(43.5)] * 7 + [request(0, http=500)]]
        s = ct.summarize(single, rounds, 3.95)
        self.assertEqual((s["singleAnswered"], s["atOnceAnswered"], s["streamsAtOnce"]), ("8/9", "15/16", 8))
        self.assertEqual((s["tokensPerSecondMedian"], s["tokensPerSecondMin"], s["tokensPerSecondMax"]), (48.4, 24.1, 50.5))
        self.assertEqual(s["tokensPerSecondByPrompt"], {"zh_explain": 47.4, "en_explain": 49.3, "en_code": 50.5})
        self.assertEqual(s["firstTokenSecondsMedian"], 1.0)
        self.assertEqual(s["atOnceTokensPerSecondPerRequest"], 42.5)

    def test_cost_is_the_hourly_price_over_the_tokens_of_all_streams_in_an_hour(self):
        # 7.20 USD per hour; 8 streams x 50 tokens per second x 3600 s = 1.44 million tokens per hour
        s = ct.summarize([request(50.0)], [[request(50.0)] * 8], 7.2)
        self.assertEqual(s["usdPerMillionOutputTokens"], 5.0)

    def test_no_cost_without_a_price_or_without_an_answer(self):
        self.assertIsNone(ct.summarize([request(50.0)], [[request(50.0)] * 8], None)["usdPerMillionOutputTokens"])
        s = ct.summarize([request(0, http=404)], [[request(0, http=404)] * 8], 7.2)
        self.assertEqual((s["tokensPerSecondMedian"], s["atOnceTokensPerSecondPerRequest"], s["usdPerMillionOutputTokens"]),
                         (None, None, None))

    def plan(self, quota, name_status):
        args = argparse.Namespace(model="m", model_version=None, template=["m--256k-nvidia-a100", "m--256k-nvidia-h100"])
        sol = f.Solution("sub", "rg", "acct", "proj", "eastus2", "https://acct.example.invalid/api/projects/proj/")
        records = {"m--256k-nvidia-a100": template("m--256k-nvidia-a100", speculative={"method": "mtp", "num_speculative_tokens": 1}),
                   "m--256k-nvidia-h100": template("m--256k-nvidia-h100", "H100_80GB")}
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(ct, "registry", return_value=("models", "assets")), \
                mock.patch.object(ct, "model_record", return_value=("7", {})), \
                mock.patch.object(ct, "template_names", return_value=sorted(records)), \
                mock.patch.object(ct, "template_record", side_effect=lambda url, name: records[name]), \
                mock.patch.object(f, "quota", side_effect=lambda sub, location, accelerator: quota[accelerator]), \
                mock.patch.object(f, "list_price", return_value=3.95), \
                mock.patch.object(f, "token", return_value="t"), \
                mock.patch.object(f, "http", return_value=(name_status, {}, {"properties": {"provisioningState": "Succeeded"}})):
            return ct.plan(args, sol, f.Receipt(Path(tmp) / "r.json"))

    def test_plan_names_one_deployment_per_template_with_its_price(self):
        model_id, units = self.plan({"A100_80GB": (1, 8), "H100_80GB": (0, 8)}, 404)
        self.assertEqual(model_id, "azureml://registries/azure-huggingface/models/m/versions/7")
        self.assertEqual([(u["deployment"], u["usdPerHour"], ct.speculative_text(u["speculative"])) for u in units],
                         [("cmp-256k-nvidia-a100", 3.95, "mtp, 1 draft token"), ("cmp-256k-nvidia-h100", 3.95, "none")])

    def test_run_stops_before_creating_when_the_quota_is_short(self):
        with self.assertRaisesRegex(f.Stop, "H100_80GB has 0 free GPUs; the comparison needs 1"):
            self.plan({"A100_80GB": (1, 8), "H100_80GB": (8, 8)}, 404)

    def test_run_stops_when_a_deployment_of_that_name_exists(self):
        with self.assertRaisesRegex(f.Stop, "cmp-256k-nvidia-a100 already exists on account acct"):
            self.plan({"A100_80GB": (1, 8), "H100_80GB": (0, 8)}, 200)

    def stop(self, existing, undeletable=()):
        args = argparse.Namespace(subscription=None, resource_group="rg", account_name=None)
        sol = f.Solution("sub", "rg", "acct", "proj", "eastus2", "https://acct.example.invalid/api/projects/proj/")
        deleted = []

        def delete(url, label):
            name = label.split()[-1]
            if name in undeletable:
                return False
            deleted.append(name)
            existing.remove(name)
            return True

        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(f, "use_subscription", return_value={"id": "sub", "name": "s"}), \
                mock.patch.object(f, "state_dir", return_value=Path(tmp)), \
                mock.patch.object(ct, "account_of", return_value=sol), \
                mock.patch.object(ct.down, "names", side_effect=lambda url: [{"name": n} for n in existing]), \
                mock.patch.object(ct.down, "delete_and_wait", side_effect=delete), \
                mock.patch.object(f, "list_all", side_effect=lambda url: (200, [{"name": n} for n in existing])):
            code = ct.cmd_stop(args)
            receipt = json.loads((Path(tmp) / "compare-stop-receipt.json").read_text(encoding="utf-8"))
        return code, deleted, existing, receipt["status"]

    def test_stop_deletes_the_comparison_deployments_and_nothing_else(self):
        self.assertEqual(self.stop(["cmp-256k-nvidia-a100", "qwen38-lora", "cmp-256k-nvidia-h200"]),
                         (0, ["cmp-256k-nvidia-a100", "cmp-256k-nvidia-h200"], ["qwen38-lora"], "PASS"))

    def test_stop_fails_while_a_comparison_deployment_is_left(self):
        self.assertEqual(self.stop(["cmp-256k-nvidia-a100", "qwen38-lora"], undeletable={"cmp-256k-nvidia-a100"}),
                         (1, [], ["cmp-256k-nvidia-a100", "qwen38-lora"], "FAIL"))


REPO = Path(__file__).resolve().parents[1]
LEVERS = REPO / "levers"


def half_up(x, places=1):
    return Decimal(str(x)).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


class Levers(unittest.TestCase):
    """The scripts and result summaries of result 6, published as they ran."""

    def run_script(self, *args, env=None):
        return subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", env=env, timeout=120)

    def test_their_own_offline_checks_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            for args in ((LEVERS / "run1" / "selftest.py",), (LEVERS / "run2" / "bench2.py", "selftest", tmp)):
                r = self.run_script(*args)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn("SELFTEST=PASS", r.stdout)

    def test_preflight_stops_before_any_call_without_an_account(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith("LEVERS_")}
        env["PATH"] = ""  # without az on the path, a call that slipped through would fail with another message
        with tempfile.TemporaryDirectory() as tmp:
            r = self.run_script(LEVERS / "run1" / "bench.py", "preflight", tmp, env=env)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("set LEVERS_SUBSCRIPTION, LEVERS_RESOURCE_GROUP and LEVERS_ACCOUNT", r.stdout + r.stderr)

    def test_summaries_hold_no_account_values(self):
        private = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|\.services\.ai\.azure\.com", re.I)
        files = sorted(LEVERS.rglob("results/*"))
        self.assertEqual(len(files), 8)
        for p in files:
            self.assertIsNone(private.search(p.read_text(encoding="utf-8")), p.name)
        plan = json.loads((LEVERS / "run1" / "results" / "results.json").read_text(encoding="utf-8"))["plan"]
        self.assertEqual((plan["account"], plan["project"]), ("<account>", "<project>"))

    def test_readme_figures_come_from_the_summaries(self):
        load = json.loads((LEVERS / "run1" / "results" / "analysis.json").read_text(encoding="utf-8"))["load"]
        a2 = json.loads((LEVERS / "run2" / "results" / "analysis.json").read_text(encoding="utf-8"))
        h = load["t1-h100"]
        total_1, total_128 = half_up(h["1"]["outputTokensPerSecondAllStreams"], 0), half_up(h["128"]["outputTokensPerSecondAllStreams"], 0)
        one_h100, one_tp2 = half_up(h["1"]["perRequestTokensPerSecondMedian"]), half_up(a2["ladders"]["b-tp2"]["1"]["perRequestTokensPerSecondMedian"])
        bf16, fp8 = (half_up(a2["ladders"][k]["1"]["perRequestTokensPerSecondMedian"]) for k in ("c-bf16-h100", "c-fp8-h100"))
        en = (REPO / "README.md").read_text(encoding="utf-8")
        cn = (REPO / "README_CN.md").read_text(encoding="utf-8")
        self.assertIn(f"total {total_1} → {total_128:,} tokens per second ({half_up(total_128 / total_1, 0)}×)", en)
        self.assertIn(f"one answer {one_h100} → {one_tp2} tokens per second ({half_up(one_tp2 / one_h100)}×)", en)
        self.assertIn(f"one answer {bf16} → {fp8} tokens per second ({half_up(fp8 / bf16)}×)", en)
        for figure in (f"{total_1} → {total_128:,}", f"{one_h100} → {one_tp2}", f"{bf16} → {fp8}"):
            self.assertIn(figure, cn)

    def test_every_script_compiles(self):
        scripts = sorted(LEVERS.rglob("*.py"))
        self.assertEqual(len(scripts), 16)
        for p in scripts:
            compile(p.read_text(encoding="utf-8"), str(p), "exec")


BYOW = REPO / "byow"


def byow_json(name):
    return json.loads((BYOW / "results" / name).read_text(encoding="utf-8"))


class Byow(unittest.TestCase):
    """The scripts that ran for result 7 (bring your own weights), on the H100 VM and on the signed-in machine, and their
    results, published as they ran apart from the replacements that TESTING.md lists."""

    def test_every_script_compiles_and_starts_with_bash(self):
        self.assertEqual(sorted(p.name for p in BYOW.glob("*.py")),
                         ["delete_deployments.py", "deploy_compare.py", "merge_lora.py", "register.py", "train_lora.py",
                          "try_unmerged_adapter.py"])
        for p in BYOW.glob("*.py"):
            compile(p.read_text(encoding="utf-8"), str(p), "exec")
        for name in ("vm_setup.sh", "run_train_merge.sh", "upload.sh"):
            self.assertTrue((BYOW / name).read_text(encoding="utf-8").startswith("#!/usr/bin/env bash\n"), name)

    def test_every_variable_the_scripts_read_is_set_in_the_readme(self):
        names = set()
        for p in BYOW.glob("*.py"):
            for node in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Subscript) and ast.unparse(node.value) == "os.environ" and isinstance(node.slice, ast.Constant):
                    names.add(node.slice.value)
                elif isinstance(node, ast.Call) and ast.unparse(node.func) == "os.environ.get" and isinstance(node.args[0], ast.Constant):
                    names.add(node.args[0].value)
                elif isinstance(node, ast.GeneratorExp) and ast.unparse(node.elt).startswith("os.environ["):
                    names |= {e.value for g in node.generators if isinstance(g.iter, ast.Tuple) for e in g.iter.elts}
        self.assertLessEqual({"BYOW_SUBSCRIPTION", "BYOW_RESOURCE_GROUP", "BYOW_ACCOUNT", "BYOW_PROJECT", "BYOW_MODEL"}, names)
        for readme in ("README.md", "README_CN.md"):
            text = (REPO / readme).read_text(encoding="utf-8")
            self.assertEqual(sorted(n for n in names if n not in text), [], readme)

    def test_training_settings_are_those_of_the_run(self):
        settings = {}
        for node in ast.parse((BYOW / "train_lora.py").read_text(encoding="utf-8")).body:
            if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Tuple):
                try:
                    values = ast.literal_eval(node.value)
                except ValueError:
                    continue
                settings.update(zip((t.id for t in node.targets[0].elts), values))
        s = byow_json("train_summary.json")
        self.assertEqual([settings[k] for k in ("RANK", "ALPHA", "BATCH", "EPOCHS", "LR", "SEED")],
                         [s["rank"], s["alpha"], s["batch"], s["epochs"], s["lr"], s["seed"]])
        self.assertEqual((s["rank"], s["batch"], s["epochs"], s["seed"]), (32, 16, 2, 42))
        self.assertEqual(s["steps"], 449 // 16 * 2)
        steps = [json.loads(line) for line in (BYOW / "results" / "train_log.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual(sum(1 for r in steps if r.get("event") == "step"), s["steps"])

    def test_merge_changed_only_the_adapted_tensors_and_kept_the_files_learn_lists(self):
        m = byow_json("merge_check.json")
        self.assertEqual(m["failures"], [])
        self.assertEqual(m["tensors_checked"], m["non_adapter_tensors_equal"] + m["adapter_modules"])
        shards = [name for name in m["files"] if name.endswith(".safetensors")]
        self.assertEqual(len(shards), 18)
        self.assertEqual(sorted(set(m["files"]) - set(shards)), sorted(m["non_weight_files_identical"]))
        self.assertTrue(all(m["non_weight_files_identical"].values()))
        self.assertLess(m["val_nll_relative_gap"], 0.02)

    def test_readme_figures_come_from_the_results(self):
        s, m = byow_json("train_summary.json"), byow_json("merge_check.json")
        start, end = (half_up(s["val_nll"][k], 2) for k in ("0", "56"))
        minutes = half_up(s["wall_seconds"] / 60)
        merged, adapter = half_up(m["val_nll_merged"], 3), half_up(m["val_nll_adapter_final"], 3)
        en = (REPO / "README.md").read_text(encoding="utf-8")
        cn = (REPO / "README_CN.md").read_text(encoding="utf-8")
        self.assertIn(f"{s['steps']} optimizer steps in {minutes} minutes; validation loss {start} before training and {end} after", en)
        self.assertIn(f"validation loss of the merged model {merged}, of the adapter {adapter}", en)
        self.assertIn(f"{m['adapter_modules']} weights changed, the other {m['non_adapter_tensors_equal']} tensors", en)
        for figure in (f"用时 {minutes} 分钟", f"验证损失训练前 {start}，训练后 {end}", f"合并后模型的验证损失 {merged}，适配器为 {adapter}",
                       f"改动了 {m['adapter_modules']} 个权重，其余 {m['non_adapter_tensors_equal']} 个张量"):
            self.assertIn(figure, cn)

    def test_results_hold_no_account_values(self):
        # an account host written out; {ACCT}.services.ai.azure.com in the client scripts is filled in at run time
        private = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|(?<!\})\.services\.ai\.azure\.com|"
                             r"blob\.core\.windows\.net|azureuser", re.I)
        files = sorted((BYOW / "results").iterdir())
        self.assertGreaterEqual(len(files), 4)
        for p in files + sorted(BYOW.glob("*.*")):
            self.assertIsNone(private.search(p.read_text(encoding="utf-8")), p.name)


DOWNLOAD = REPO / "download"
sys.path.insert(0, str(DOWNLOAD))
import check_download as cd  # noqa: E402

ADDRESS = "https://store.blob.core.windows.net/c-mw/model_a/sampler_weights/final"


def registered(name, managed_by="FineTuning", weight="LoRA"):
    return {"name": name, "version": "1", "weightType": weight, "managedBy": managed_by,
            "systemManaged": managed_by is not None, "blobUri": ADDRESS}


class Download(unittest.TestCase):
    """download/check_download.py of result 8 and its published result."""

    def result(self):
        return json.loads((DOWNLOAD / "results" / "download_check.json").read_text(encoding="utf-8"))

    def test_three_forms_of_the_address(self):
        forms = [("address in its record", ADDRESS), ("same address with a trailing slash", ADDRESS + "/"),
                 ("container of that address", "https://store.blob.core.windows.net/c-mw")]
        self.assertEqual(cd.address_forms(ADDRESS), forms)
        self.assertEqual(cd.address_forms(ADDRESS + "/"), forms)

    def test_default_takes_every_model_of_foundry_training_and_no_uploaded_model(self):
        models = [registered("model_b-final"), registered("uploaded", managed_by=None), registered("model_a-28"),
                  registered("model_c-final", weight="FullWeight")]
        self.assertEqual([m["name"] for m in cd.trained_models(models, [])], ["model_a-28", "model_b-final", "model_c-final"])

    def test_a_named_model_is_checked_and_an_unknown_name_or_no_trained_model_stops(self):
        models = [registered("uploaded", managed_by=None)]
        self.assertEqual([m["name"] for m in cd.trained_models(models, ["uploaded"])], ["uploaded"])
        with self.assertRaisesRegex(f.Stop, "--model other: the project has no model with this name. Its models: uploaded"):
            cd.trained_models(models, ["other"])
        with self.assertRaisesRegex(f.Stop, "The project has no model registered by Foundry training"):
            cd.trained_models(models, [])

    def test_a_refusal_is_recorded_with_the_service_message(self):
        refusal = (400, {}, {"error": {"code": "UserError", "message": "BlobUri is invalid for the asset in request."}})
        with mock.patch.object(cd.f, "http", return_value=refusal) as http:
            record = cd.check("https://a.example/api/projects/p", registered("model_a-final"))
        self.assertEqual([c.args[2] for c in http.call_args_list], [{"blobUri": a} for _, a in cd.address_forms(ADDRESS)])
        self.assertTrue(all(c.args[1].endswith("/models/model_a-final/versions/1/credentials?api-version=v1")
                            for c in http.call_args_list))
        self.assertEqual({(a["http"], a["errorCode"], a["message"]) for a in record["attempts"]},
                         {(400, "UserError", "BlobUri is invalid for the asset in request.")})
        self.assertFalse(record["canBeDownloaded"])

    def test_a_credential_is_never_kept(self):
        sas = "https://store.blob.core.windows.net/c-mw/model_a?sv=2026-01-01&sp=rl&sr=c&se=2026-12-22T20:00:00Z&sig=SECRET"
        granted = (200, {}, {"blobReference": {"credential": {"sasUri": sas}}})
        with mock.patch.object(cd.f, "http", return_value=granted):
            record = cd.check("https://a.example/api/projects/p", registered("model_a-final"))
        self.assertTrue(record["canBeDownloaded"])
        self.assertEqual(record["attempts"][0]["sas"], {"sv": "2026-01-01", "sp": "rl", "sr": "c", "se": "2026-12-22T20:00:00Z"})
        self.assertNotIn("SECRET", json.dumps(record))
        self.assertNotIn("sig", json.dumps(record))

    def test_published_result_holds_no_account_values(self):
        text = (DOWNLOAD / "results" / "download_check.json").read_text(encoding="utf-8")
        private = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|[0-9a-f]{32}|model_[0-9a-f]{8}|"
                             r"(?<!<account>)\.services\.ai\.azure\.com|(?<!<storage account>)\.blob\.core\.windows\.net|"
                             r"accounts/(?!<account>/)", re.I)
        self.assertIsNone(private.search(text))
        self.assertEqual(self.result()["projectEndpoint"], "https://<account>.services.ai.azure.com/api/projects/<project>")

    def test_published_answers_and_the_readme_figures(self):
        r = self.result()
        models = r["models"]
        attempts = [a for m in models for a in m["attempts"]]
        n, k, yes = len(models), len(attempts), sum(m["canBeDownloaded"] for m in models)
        self.assertEqual((r["modelsInProject"], n, k, yes), (8, 8, 24, 0))
        self.assertTrue(all(m["weightType"] == "LoRA" and m["managedBy"] == "FineTuning" and m["systemManaged"] for m in models))
        self.assertEqual({(a["http"], a["errorCode"]) for a in attempts}, {(400, "UserError")})
        for m in models:  # each answer names the model and the address of its own request
            echoed = [re.fullmatch(r"BlobUri is invalid for the asset in request\. assetId (.+?), blobUri (.+)", a["message"]).groups()
                      for a in m["attempts"]]
            self.assertEqual([address for _, address in echoed], [address for _, address in cd.address_forms(echoed[0][1])])
            self.assertTrue(all(asset.endswith(f"/models/{m['name']}/versions/{m['version']}") for asset, _ in echoed))
        requests = {}
        for m in models:
            training = re.match(r"model_<training (\d)>", m["name"]).group(1)
            requests[training] = requests.get(training, 0) + len(m["attempts"])
        seconds = round((datetime.fromisoformat(r["finished"]) - datetime.fromisoformat(r["started"])).total_seconds())
        en = (REPO / "README.md").read_text(encoding="utf-8")
        cn = (REPO / "README_CN.md").read_text(encoding="utf-8")
        for text, header, total in (
                (en, "| Models that Foundry training registered in the project of the second test |",
                 f"| {k} | HTTP 400, {k} of {k}: read credentials for none |"),
                (cn, "| 第二次测试的项目里，由 Foundry 训练注册的模型 |",
                 f"| {k} | HTTP 400，{k} 次中 {k} 次：一个读取凭据也没拿到 |")):
            rows = text.split(header)[1].split("\n\n")[0].splitlines()[2:]
            self.assertEqual([int(row.split(" | ")[2]) for row in rows[:-1]], [requests[t] for t in sorted(requests)])
            self.assertTrue(rows[-1].endswith(total), rows[-1])
            self.assertIn(f"RESULT: {yes} of {n} model(s) can be downloaded", text)
            self.assertIn(f"<project>: {r['modelsInProject']} model(s), {n} to check", text)
        self.assertIn(f"Foundry refused all {k} requests with HTTP 400", en)
        self.assertIn(f"sent its {k} requests for read credentials in {seconds} seconds", en)
        self.assertIn(f"Foundry 对全部 {k} 个请求都回 HTTP 400", cn)
        self.assertIn(f"再在 {seconds} 秒内发完 {k} 个申请读取凭据的请求", cn)


if __name__ == "__main__":
    unittest.main()
