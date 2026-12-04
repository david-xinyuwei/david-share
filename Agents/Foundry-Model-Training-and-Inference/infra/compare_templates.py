"""Compare deployment templates of one catalog model on Managed compute.

  python infra/compare_templates.py templates
      No cost. Lists the model's deployment templates from the Foundry model catalog: GPUs per instance, context
      length, runtime image, whether the template serves LoRA adapters, and its speculative-decoding setting.
      Speculative decoding (for example MTP, multi-token prediction) is part of the template; the request that creates
      a deployment has no field for it.

  python infra/compare_templates.py run --resource-group <name>
      Billed per GPU-hour. Creates one deployment per template in the Foundry account of the resource group, measures it
      through the account endpoint and deletes it right after its own measurement. Default: the three single-GPU
      templates of Qwen3.8-27B, on A100 80 GB (MTP), H100 80 GB (no speculative decoding) and H200 141 GB (MTP).
      With --dry-run it stops after the checks and creates nothing.

  python infra/compare_templates.py stop --resource-group <name>
      Deletes the comparison deployments an interrupted run left behind and waits until they are gone.

Measured per deployment, from the caller's side: minutes from the accepted create request to Succeeded, seconds to the
first HTTP 200, then streamed chat completions at temperature 0 with max_tokens 600 and reasoning left on: 3 prompts x
3 runs one at a time, then 2 rounds of 8 requests at once. Tokens per second = (completion tokens - 1) / (end of the
stream - first token), as in verify.py.

Results: ~/.foundry-lora/<resource group>/compare-<time>/results.json and requests.jsonl (one line per request)
Receipt: ~/.foundry-lora/<resource group>/compare-receipt.json    Exit code: 0 = measured and everything deleted, 1 = not.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import hashlib
import json
import re
import statistics
import threading
import time
import urllib.error
import urllib.request

import down
import foundry as f

REGISTRY = "azure-huggingface"
MODEL = "qwen--qwen3.8-27b"
TEMPLATES = ("qwen--qwen3-8-27b--256k-nvidia-a100", "qwen--qwen3-8-27b--256k-nvidia-h100",
             "qwen--qwen3-8-27b--256k-nvidia-h200")
API_MODEL = "2021-10-01-dataplanepreview"
API_TEMPLATE = "2026-05-01-preview"
NAME_PREFIX = "cmp-"
# The prompts the README's numbers were measured with. The first is the speed prompt of verify.py (Chinese: "about 300
# characters on how a company picks the GPU type and the number of instances when it serves an open-source model").
PROMPTS = {
    "zh_explain": "请用中文写一段约 300 字的说明：企业在 Azure 上用 Managed Compute 部署开源模型时，怎样根据业务量选择 GPU 型号和实例数。",
    "en_explain": "Explain in about 300 words how a company picks the GPU type and the number of instances when it serves "
                  "an open-source model on Managed Compute.",
    "en_code": "Write a Python function that parses an ISO 8601 date-time string into a datetime object without "
               "third-party libraries. Include type hints, a docstring and five unit tests.",
}
RUNS, MAX_TOKENS, CONCURRENCY, ROUNDS = 3, 600, 8, 2
PROVISION_MINUTES = 40   # per deployment: create request -> Succeeded
READY_MINUTES = 12       # per deployment: Succeeded -> first HTTP 200
RESERVE_MINUTES = 8      # a deployment that is not ready this long before --max-minutes is deleted unmeasured

_lock = threading.Lock()


def log(message: str) -> None:
    with _lock:
        f.log(message)


def parse_args():
    p = argparse.ArgumentParser(description="List a model's deployment templates, or deploy several of them, measure and delete them.")
    sub = p.add_subparsers(dest="command", required=True)
    t = sub.add_parser("templates", help="no cost: list the model's deployment templates and their speculative-decoding setting")
    r = sub.add_parser("run", help="billed: create one deployment per template, measure it, delete it")
    s = sub.add_parser("stop", help="delete the comparison deployments of an interrupted run")
    for c in (t, r, s):
        c.add_argument("--subscription", help="subscription name or ID (default: the Azure CLI's current subscription)")
    for c in (t, r):
        c.add_argument("--model", default=MODEL, help="model name in the catalog registry (default %(default)s)")
        c.add_argument("--model-version", help="model version (default: the catalog's latest version)")
    for c in (r, s):
        c.add_argument("--resource-group", required=True)
        c.add_argument("--account-name", help="Foundry account to use (default: the account that up.py created in the resource group)")
    r.add_argument("--template", action="append", default=[], metavar="NAME",
                   help="deployment template to compare; repeat it for each template (default: the three single-GPU templates of Qwen3.8-27B)")
    r.add_argument("--max-minutes", type=int, default=60,
                   help="hard stop: this long after the first create request, every deployment that is left is deleted (default %(default)s)")
    r.add_argument("--dry-run", action="store_true", help="run the checks, print what would be created and its list price, create nothing")
    return p.parse_args()


# ---------------------------------------------------------------- the model catalog: templates and their settings

def registry() -> tuple[str, str]:
    """(URL of the registry's models, URL of its other assets), from the registry's discovery record."""
    code, _, d = f.http("GET", f"https://eastus.api.azureml.ms/registrymanagement/v1.0/registries/{REGISTRY}/discovery")
    if code != 200 or not isinstance(d, dict):
        raise f.Stop(f"The model catalog registry {REGISTRY} did not answer: HTTP {code} {f.brief(d, 200)}")
    scope = (f"subscriptions/{d['subscriptionId']}/resourceGroups/{d['resourceGroup']}"
             f"/providers/Microsoft.MachineLearningServices/registries/{REGISTRY}")
    return (f"{d['primaryRegionResourceProviderUri']}mferp/managementfrontend/{scope}",
            f"https://{d['primaryRegion']}.api.azureml.ms/genericasset/v2.0/{scope}")


def model_record(models_url: str, model: str, version: str | None) -> tuple[str, dict]:
    """(version, version record) of a catalog model; the latest version when none is named."""
    if not version:
        code, _, container = f.http("GET", f"{models_url}/models/{model}?api-version={API_MODEL}")
        version = ((container.get("properties") or {}).get("latestVersion") if isinstance(container, dict) else None)
        if code != 200 or not version:
            raise f.Stop(f"Model {model} was not found in the catalog registry {REGISTRY}: HTTP {code} {f.brief(container, 200)}")
    code, _, record = f.http("GET", f"{models_url}/models/{model}/versions/{version}?api-version={API_MODEL}")
    if code != 200 or not isinstance(record, dict):
        raise f.Stop(f"Model {model} version {version} could not be read: HTTP {code} {f.brief(record, 200)}")
    return str(version), record


def template_names(model_rec: dict) -> list[str]:
    """Names of the deployment templates a model version allows."""
    props = model_rec.get("properties") or {}
    refs = list(props.get("allowedDeploymentTemplates") or []) + [props.get("defaultDeploymentTemplate") or {}]
    found = (re.search(r"deploymenttemplates/([^/]+)/", ref.get("assetId") or "") for ref in refs)
    return sorted({m.group(1) for m in found if m})


def template_record(assets_url: str, name: str) -> dict:
    code, _, record = f.http("GET", f"{assets_url}/deploymenttemplates/{name}/labels/latest?api-version={API_TEMPLATE}")
    if code != 200 or not isinstance(record, dict):
        raise f.Stop(f"Deployment template {name} could not be read: HTTP {code} {f.brief(record, 200)}")
    return record


def card_row(record: dict, label: str) -> str | None:
    """One row of the table in the template's description, for example 'Speculative decoding'."""
    m = re.search(r"\*\*" + re.escape(label) + r"\*\*\s*\|\s*([^|\n]+)", record.get("description") or "")
    return m.group(1).strip() if m else None


def template_facts(record: dict) -> dict:
    """What a deployment template fixes: GPUs, context length, runtime image, LoRA, speculative decoding."""
    env = record.get("environmentVariables") or {}
    gpu = (record.get("acceleratorMaps") or [{}])[0]
    image = re.search(r"/environments/([^/]+)/", record.get("environmentId") or "")
    speculative = env.get("AZ_VLLM_SPECULATIVE_CONFIG")
    return {"template": record.get("name"), "templateVersion": record.get("version"),
            "accelerator": gpu.get("acceleratorType"), "gpusPerInstance": gpu.get("numberOfAcceleratorsPerModelInstance"),
            "contextTokens": int(env["AZ_VLLM_MAX_MODEL_LEN"]) if str(env.get("AZ_VLLM_MAX_MODEL_LEN") or "").isdigit() else None,
            "runtimeImage": image.group(1) if image else None,
            "lora": bool((record.get("lora") or {}).get("enabled")),
            "speculative": json.loads(speculative) if speculative else None,
            "speculativeCardRow": card_row(record, "Speculative decoding"),
            "tuningCardRow": card_row(record, "NVIDIA tuning") or card_row(record, "AMD tuning")}


def speculative_text(setting: dict | None) -> str:
    """'mtp, 2 draft tokens' for {"method": "mtp", "num_speculative_tokens": 2}; 'none' when the template sets nothing."""
    if not setting:
        return "none"
    n = setting.get("num_speculative_tokens")
    return str(setting.get("method")) + (f", {n} draft token{'' if n == 1 else 's'}" if n else "")


def deployment_name(template: str) -> str:
    """Name of the comparison deployment of a template: the prefix and the template's last part, at most 64 characters."""
    return (NAME_PREFIX + re.sub(r"[^A-Za-z0-9-]", "-", template.split("--")[-1]))[:64].rstrip("-")


def cmd_templates(args) -> int:
    f.use_subscription(args.subscription)
    models_url, assets_url = registry()
    version, record = model_record(models_url, args.model, args.model_version)
    facts = [template_facts(template_record(assets_url, name)) for name in template_names(record)]
    facts.sort(key=lambda t: (t["speculative"] is None, t["lora"], str(t["accelerator"]), t["gpusPerInstance"] or 0, t["template"]))
    for t in facts:
        print(f"{t['template']}: {t['gpusPerInstance']} x {t['accelerator']}; context {t['contextTokens']} tokens; "
              f"runtime image {t['runtimeImage']}; serves LoRA adapters {'yes' if t['lora'] else 'no'}; "
              f"speculative decoding {speculative_text(t['speculative'])}")
    on = sum(1 for t in facts if t["speculative"])
    print(f"\n{len(facts)} deployment templates of {args.model} version {version}; {on} of them set speculative decoding.")
    return 0


# ---------------------------------------------------------------- one request, one deployment

def stream(sol, deployment: str, prompt_key: str, tag: str) -> dict:
    """One streamed completion (the method of verify.py): time to first token and tokens per second."""
    body = {"model": deployment, "messages": [{"role": "user", "content": PROMPTS[prompt_key]}], "temperature": 0,
            "max_tokens": MAX_TOKENS, "stream": True, "stream_options": {"include_usage": True}}
    req = urllib.request.Request(sol.chat_url, data=json.dumps(body).encode("utf-8"), method="POST", headers={
        "Authorization": "Bearer " + f.token(f.AI_AUDIENCE), "Content-Type": "application/json"})
    rec = {"deployment": deployment, "tag": tag, "prompt": prompt_key, "sent": f.now(), "http": None}
    started, first, usage, answer, reasoning = time.time(), None, None, [], 0
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            rec["http"] = resp.status
            for raw in resp:
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data:") or line == "data: [DONE]":
                    continue
                event = json.loads(line[5:])
                for choice in event.get("choices") or []:
                    delta = choice.get("delta") or {}
                    thought = delta.get("reasoning") or delta.get("reasoning_content")
                    if delta.get("content") or thought:
                        first = first or time.time()
                        answer.append(delta.get("content") or "")
                        reasoning += len(thought or "")
                    if choice.get("finish_reason"):
                        rec["finishReason"] = choice["finish_reason"]
                usage = event.get("usage") or usage
    except urllib.error.HTTPError as e:
        rec["http"], rec["error"] = e.code, e.read().decode("utf-8", "replace")[:600]
    except (OSError, ValueError) as e:
        rec["http"], rec["error"] = rec["http"] or 0, f"{type(e).__name__}: {e}"
    ended = time.time()
    tokens = (usage or {}).get("completion_tokens")
    text = "".join(answer)
    rec.update({"firstTokenSeconds": round(first - started, 3) if first else None, "totalSeconds": round(ended - started, 3),
                "promptTokens": (usage or {}).get("prompt_tokens"), "completionTokens": tokens,
                "tokensPerSecond": round((tokens - 1) / (ended - first), 2) if tokens and first and ended > first else None,
                "answerChars": len(text), "reasoningChars": reasoning,
                "answerSha256": hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]})
    return rec


def measure(sol, deployment: str) -> dict:
    """The warm-up request, 3 prompts x 3 runs one at a time, then 2 rounds of 8 requests at once."""
    warmup = stream(sol, deployment, "zh_explain", "warmup")
    log(f"{deployment}: warm-up HTTP {warmup['http']}, {warmup['tokensPerSecond']} tokens per second")
    single = []
    for key in PROMPTS:
        for i in range(RUNS):
            r = stream(sol, deployment, key, f"single-{key}-{i + 1}")
            single.append(r)
            log(f"{deployment}: one at a time, {key} run {i + 1}: HTTP {r['http']}, first token after {r['firstTokenSeconds']} s, "
                f"{r['completionTokens']} tokens, {r['tokensPerSecond']} tokens per second")
    rounds = []
    for n in range(ROUNDS):
        with cf.ThreadPoolExecutor(CONCURRENCY) as pool:
            batch = list(pool.map(lambda i: stream(sol, deployment, "zh_explain", f"at-once-{n + 1}-{i + 1}"), range(CONCURRENCY)))
        rounds.append(batch)
        rates = [r["tokensPerSecond"] for r in batch if r["http"] == 200 and r["tokensPerSecond"]]
        log(f"{deployment}: {CONCURRENCY} at once, round {n + 1}: {len(rates)} of {CONCURRENCY} answered, "
            f"{round(statistics.median(rates), 1) if rates else None} tokens per second per request (median)")
    return {"warmup": warmup, "single": single, "rounds": rounds}


def summarize(single: list[dict], rounds: list[list[dict]], usd_per_hour: float | None) -> dict:
    """The figures the README quotes, from the request records of one deployment."""
    ok = [r for r in single if r.get("http") == 200 and r.get("tokensPerSecond")]
    rates = [r["tokensPerSecond"] for r in ok]
    at_once = [r for batch in rounds for r in batch]
    answered = [r for r in at_once if r.get("http") == 200 and r.get("tokensPerSecond")]
    per_request = statistics.median(r["tokensPerSecond"] for r in answered) if answered else None
    streams = max((len(batch) for batch in rounds), default=0)
    by_prompt = {}
    for r in ok:
        by_prompt.setdefault(r["prompt"], []).append(r["tokensPerSecond"])
    return {
        "singleAnswered": f"{len(ok)}/{len(single)}",
        "tokensPerSecondMedian": round(statistics.median(rates), 1) if rates else None,
        "tokensPerSecondMin": round(min(rates), 1) if rates else None,
        "tokensPerSecondMax": round(max(rates), 1) if rates else None,
        "firstTokenSecondsMedian": round(statistics.median(r["firstTokenSeconds"] for r in ok), 2) if ok else None,
        "tokensPerSecondByPrompt": {key: round(statistics.median(values), 1) for key, values in by_prompt.items()},
        "streamsAtOnce": streams,
        "atOnceAnswered": f"{len(answered)}/{len(at_once)}",
        "atOnceTokensPerSecondPerRequest": round(per_request, 1) if per_request else None,
        # list price / tokens produced in an hour by that many streams at the per-request median rate
        "usdPerMillionOutputTokens": round(usd_per_hour / (streams * per_request * 3600) * 1e6, 2)
        if usd_per_hour and per_request and streams else None,
    }


def result_line(d: dict) -> str:
    s = d.get("summary")
    head = (f"{d['deployment']}: {d['gpusPerInstance']} x {d['accelerator']}; speculative decoding {speculative_text(d['speculative'])}; "
            + (f"{d['usdPerHour']} USD per hour" if d.get("usdPerHour") else "list price could not be read"))
    if not s:
        return head + f"; not measured: {d['stage']}" + (f" ({d['cause']})" if d.get("cause") else "")
    by_prompt = " / ".join(str(v) for v in s["tokensPerSecondByPrompt"].values())
    return (head + f"; Succeeded after {d['minutesToSucceeded']} min; one request at a time {s['tokensPerSecondMedian']} tokens per second "
            f"(median of {s['singleAnswered'].split('/')[0]}; {s['tokensPerSecondMin']} to {s['tokensPerSecondMax']}); by prompt {by_prompt}; "
            f"first token after {s['firstTokenSecondsMedian']} s; {s['streamsAtOnce']} at once {s['atOnceTokensPerSecondPerRequest']} "
            f"tokens per second per request ({s['atOnceAnswered'].replace('/', ' of ')} answered); "
            f"{s['usdPerMillionOutputTokens']} USD per million output tokens with {s['streamsAtOnce']} streams")


# ---------------------------------------------------------------- run

def account_of(subscription: str, resource_group: str, account_name: str | None) -> f.Solution:
    if not account_name:
        return f.require_solution(subscription, resource_group, f.DEFAULT_TARGET)
    account_id = (f"/subscriptions/{subscription}/resourceGroups/{resource_group}"
                  f"/providers/Microsoft.CognitiveServices/accounts/{account_name}")
    code, _, account = f.http("GET", f"{account_id}?api-version={f.API_ACCOUNT}")
    if code != 200:
        raise f.Stop(f"Foundry account {account_name} was not found in resource group {resource_group}: HTTP {code} {f.brief(account, 200)}")
    code, projects = f.list_all(f"{account_id}/projects?api-version={f.API_ACCOUNT}")
    for project in projects if code == 200 else []:
        endpoint = ((project.get("properties") or {}).get("endpoints") or {}).get("AI Foundry API")
        if endpoint:
            return f.Solution(subscription, resource_group, account_name, project["name"].split("/")[-1],
                              account.get("location", ""), endpoint)
    raise f.Stop(f"Foundry account {account_name} has no project with an 'AI Foundry API' endpoint. Create a project in it first.")


def plan(args, sol, receipt) -> tuple[str, list[dict]]:
    """Read the templates, the quota, the list price and the names; stop before anything is created when one does not fit."""
    t0 = time.time()
    models_url, assets_url = registry()
    version, record = model_record(models_url, args.model, args.model_version)
    model_id = f"azureml://registries/{REGISTRY}/models/{args.model}/versions/{version}"
    allowed = template_names(record)
    units = []
    for template in args.template or TEMPLATES:
        if template not in allowed:
            raise f.Stop(f"Deployment template {template} is not a template of {args.model} version {version}. "
                         "`python infra/compare_templates.py templates` lists the templates of the model.")
        facts = template_facts(template_record(assets_url, template))
        units.append({"deployment": deployment_name(template), **facts, "stage": "NEW", "deleted": None})
    receipt.add("Templates read from the model catalog", "PASS", "; ".join(
        f"{u['template']}: {u['gpusPerInstance']} x {u['accelerator']}, speculative decoding {speculative_text(u['speculative'])}"
        for u in units), time.time() - t0, model=model_id)

    t0, notes, need = time.time(), [], {}
    for u in units:
        need[u["accelerator"]] = need.get(u["accelerator"], 0) + (u["gpusPerInstance"] or 0)
    for accelerator, gpus in need.items():
        q = f.quota(sol.subscription, sol.location, accelerator)
        price = f.list_price(f"Mngd {accelerator} Gl")
        for u in units:
            if u["accelerator"] == accelerator:
                u["usdPerGpuHour"] = price
                u["usdPerHour"] = round(price * u["gpusPerInstance"], 2) if price else None
        if q is not None and q[1] - q[0] < gpus:
            raise f.Stop(f"Global managed compute quota for {accelerator} has {q[1] - q[0]} free GPUs; the comparison needs {gpus}. "
                         "Request quota: https://learn.microsoft.com/azure/foundry/how-to/deploy-models-managed#request-more-quota "
                         "or name other templates with --template.")
        notes.append(f"{accelerator}: " + (f"{q[0]} used of {q[1]} GPUs" if q else "quota could not be read")
                     + f", {gpus} needed, " + (f"{price} USD per GPU-hour" if price else "list price could not be read"))
    receipt.add("Quota and list price", "PASS", "; ".join(notes), time.time() - t0)

    t0 = time.time()
    for u in units:
        code, _, body = f.http("GET", sol.target_url(u["deployment"]))
        if code != 404:
            raise f.Stop(f"A deployment named {u['deployment']} already exists on account {sol.account} "
                         f"({f.state_of(body) or f'HTTP {code}'}) and may be billed. "
                         f"`python infra/compare_templates.py stop --resource-group {sol.resource_group}` deletes it.")
    receipt.add("Deployment names are free", "PASS", ", ".join(u["deployment"] for u in units), time.time() - t0)
    f.token(f.AI_AUDIENCE)  # fetched once here; the measuring threads then share the cached token
    return model_id, units


def one_deployment(sol, model_id: str, u: dict, cap_at: float, save) -> None:
    """Create -> Succeeded -> first HTTP 200 -> measure -> delete. Whatever happens after the create request, delete."""
    name, url, created = u["deployment"], sol.target_url(u["deployment"]), False
    try:
        request = {"sku": {"name": "GlobalManagedCompute", "capacity": 1},
                   "properties": {"model": model_id,
                                  "deploymentTemplate": f"azureml://registries/{REGISTRY}/deploymenttemplates/{u['template']}/labels/latest",
                                  "acceleratorType": u["accelerator"], "versionUpgradeOption": "NoAutoUpgrade"}}
        u["createRequest"] = request
        for _ in range(10):  # the account accepts one write at a time
            code, _, body = f.http("PUT", url, request)
            if code != 409:
                break
            log(f"{name}: the account is busy with another operation (HTTP 409); retrying in 30 s")
            time.sleep(30)
        if code not in (200, 201, 202):
            u.update(stage="CREATE_REJECTED", cause=f"HTTP {code} {f.brief(body, 600)}")
            log(f"{name}: the create request was rejected: HTTP {code} {f.brief(body, 400)}")
            return
        created, t_create = True, time.time()
        u.update(stage="PROVISIONING", createAccepted=f.now())
        log(f"{name}: create request accepted (HTTP {code}); {u['gpusPerInstance']} x {u['accelerator']}, {u['usdPerHour']} USD per hour at list price")
        save()
        last = None
        while True:
            code, _, body = f.http("GET", url)
            current = f.state_of(body) or f"HTTP {code}"
            if current != last:
                log(f"{name}: {current} ({(time.time() - t_create) / 60:.1f} min)")
                last = current
            if current in ("Succeeded", "Failed", "Canceled"):
                break
            if time.time() - t_create > PROVISION_MINUTES * 60 or time.time() > cap_at - RESERVE_MINUTES * 60:
                u.update(stage="PROVISION_TIMEOUT", cause=f"still {current} after {(time.time() - t_create) / 60:.1f} min")
                log(f"{name}: not Succeeded in time ({current}); it is deleted without a measurement")
                return
            time.sleep(20)
        if current != "Succeeded":
            u.update(stage="PROVISION_" + current.upper(), cause=f.brief(body, 600))
            log(f"{name}: ended as {current}: {f.brief(body, 400)}")
            return
        t_ok = time.time()
        u.update(stage="WAITING_FIRST_200", succeededAt=f.now(), minutesToSucceeded=round((t_ok - t_create) / 60, 1))
        save()
        while True:
            code, reply, _ = f.chat(sol, name, [{"role": "user", "content": "Reply with the single word: ready"}], max_tokens=8, timeout=120)
            if code == 200:
                break
            if time.time() - t_ok > READY_MINUTES * 60 or time.time() > cap_at - RESERVE_MINUTES * 60:
                u.update(stage="NOT_READY", cause=f"no HTTP 200 within {(time.time() - t_ok) / 60:.1f} min of Succeeded; last answer HTTP {code} {f.brief(reply, 200)}")
                log(f"{name}: {u['cause']}; it is deleted without a measurement")
                return
            time.sleep(15)
        u.update(stage="MEASURING", secondsToFirst200=round(time.time() - t_ok, 1))
        log(f"{name}: first HTTP 200 {u['secondsToFirst200']} s after Succeeded; measuring")
        save()
        records = measure(sol, name)
        u.update(stage="MEASURED", records=records, summary=summarize(records["single"], records["rounds"], u["usdPerHour"]))
        log(f"{name}: measured")
    except Exception as e:  # noqa: BLE001  a failed measurement must not keep a billed deployment alive
        u.update(stage="ERROR", cause=f"{type(e).__name__}: {e}")
        log(f"{name}: error {type(e).__name__}: {e}")
    finally:
        if created:
            u["deleteRequested"] = f.now()
            save()
            u["deleted"] = down.delete_and_wait(url, f"managed compute deployment {name}")
            u["goneAt"] = f.now() if u["deleted"] else None
        else:
            u["deleted"] = True
        save()


def cmd_run(args) -> int:
    account = f.use_subscription(args.subscription)
    folder = f.state_dir(args.resource_group)
    receipt = f.Receipt(folder / "compare-receipt.json", resourceGroup=args.resource_group, dryRun=args.dry_run)
    try:
        sol = account_of(account["id"], args.resource_group, args.account_name)
        receipt.add("Sign-in and Foundry account", "PASS", f"subscription {account['name']}; account {sol.account} in {sol.location}; endpoint {sol.endpoint}")
        model_id, units = plan(args, sol, receipt)
    except f.Stop as e:
        receipt.add("Checks before anything is created", "FAIL", str(e))
        receipt.close()
        raise
    hourly = [u["usdPerHour"] for u in units]
    rate = f"{round(sum(hourly), 2)} USD per hour together at list price" if all(hourly) else "billed per GPU-hour"
    if args.dry_run:
        receipt.add("Dry run", "PASS", f"would create {len(units)} deployments of {model_id.split('/models/')[-1]}: "
                                       f"{', '.join(u['deployment'] for u in units)}; {rate} while they exist; nothing was created")
        print(f"\nRESULT: {receipt.close()}   receipt: {receipt.path}")
        return 0
    run_dir = folder / f"compare-{time.strftime('%Y%m%d-%H%M%S')}"
    run_dir.mkdir()
    started, cap_at = f.now(), time.time() + args.max_minutes * 60
    state = {"started": started, "account": sol.account, "location": sol.location, "model": model_id}

    def save() -> None:
        with _lock:
            slim = [{k: v for k, v in u.items() if k != "records"} for u in units]
            (run_dir / "state.json").write_text(json.dumps({**state, "updated": f.now(), "deployments": slim},
                                                           ensure_ascii=False, indent=1), encoding="utf-8")

    save()
    log(f"creating {len(units)} deployments of {model_id.split('/models/')[-1]}: {rate} while they exist. Each is deleted right "
        f"after its own measurement; {args.max_minutes} minutes from now every deployment that is left is deleted.")
    threads = [threading.Thread(target=one_deployment, args=(sol, model_id, u, cap_at, save), daemon=True) for u in units]
    try:
        for t in threads:
            t.start()
            time.sleep(5)
        while any(t.is_alive() for t in threads) and time.time() < cap_at:
            time.sleep(10)
    except KeyboardInterrupt:
        log("interrupted: deleting the deployments of this run")
    finally:
        t0 = time.time()
        for u in units:  # nothing of this run may stay deployed, whatever happened above
            if u["deleted"] is not True:
                log(f"{u['deployment']}: still present at the end; deleting")
                u["deleted"] = down.delete_and_wait(sol.target_url(u["deployment"]), f"managed compute deployment {u['deployment']}")
        code, items = f.list_all(sol.target_url(collection=True))
        left = [t["name"] for t in items if t["name"] in {u["deployment"] for u in units}] if code == 200 else None
        gone = left == [] and all(u["deleted"] is True for u in units)
        measured = [u["deployment"] for u in units if u["stage"] == "MEASURED"]
        with (run_dir / "requests.jsonl").open("w", encoding="utf-8") as out:
            for u in units:
                recs = u.pop("records", None) or {}
                for r in [recs.get("warmup")] + recs.get("single", []) + [x for batch in recs.get("rounds", []) for x in batch]:
                    if r:
                        out.write(json.dumps({"template": u["template"], **r}, ensure_ascii=False) + "\n")
        results = {"about": "infra/compare_templates.py run: one deployment per deployment template, measured from the caller's side",
                   "started": started, "finished": f.now(), "account": sol.account, "location": sol.location, "model": model_id,
                   "method": {"prompts": PROMPTS, "runsPerPrompt": RUNS, "maxTokens": MAX_TOKENS, "temperature": 0,
                              "streamsAtOnce": CONCURRENCY, "rounds": ROUNDS,
                              "tokensPerSecond": "(completion tokens - 1) / (end of the stream - first token)",
                              "usdPerMillionOutputTokens": "list price per hour / (streams at once x tokens per second per request x 3600) x 1,000,000"},
                   "deployments": units, "deploymentsOfThisRunLeft": left}
        (run_dir / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
        save()
        receipt.add("Measured", "PASS" if len(measured) == len(units) else "FAIL",
                    f"{len(measured)} of {len(units)} deployments: {', '.join(measured) or 'none'}; results in {run_dir.name}/results.json")
        receipt.add("Comparison deployments deleted", "PASS" if gone else "FAIL",
                    f"still present: {left if left is None else (left or 'none')}", time.time() - t0)
        for u in units:
            log(result_line(u))
        if not gone:
            log(f"A comparison deployment may still exist and be billed: run `python infra/compare_templates.py stop "
                f"--resource-group {args.resource_group}` and read its result.")
        status = receipt.close()
        print(f"\nRESULT: {status}   receipt: {receipt.path}")
    return 0 if status == "PASS" else 1


def cmd_stop(args) -> int:
    sub = f.use_subscription(args.subscription)["id"]
    receipt = f.Receipt(f.state_dir(args.resource_group) / "compare-stop-receipt.json", resourceGroup=args.resource_group)
    sol = account_of(sub, args.resource_group, args.account_name)
    t0 = time.time()
    ours = [t["name"] for t in down.names(sol.target_url(collection=True)) if t["name"].startswith(NAME_PREFIX)]
    f.log(f"comparison deployments on account {sol.account}: {', '.join(ours) or 'none'}")
    left = [n for n in ours if not down.delete_and_wait(sol.target_url(n), f"managed compute deployment {n}")]
    code, items = f.list_all(sol.target_url(collection=True))
    remaining = [t["name"] for t in items if t["name"].startswith(NAME_PREFIX)] if code == 200 else None
    receipt.add("Comparison deployments deleted", "PASS" if not left and remaining == [] else "FAIL",
                f"deleted {len(ours) - len(left)}; still present: {remaining if remaining is None else (remaining or 'none')}", time.time() - t0)
    status = receipt.close()
    print(f"\nRESULT: {status}   receipt: {receipt.path}")
    return 0 if status == "PASS" else 1


def main() -> int:
    args = parse_args()
    return {"templates": cmd_templates, "run": cmd_run, "stop": cmd_stop}[args.command](args)


if __name__ == "__main__":
    f.main_guard(main)
