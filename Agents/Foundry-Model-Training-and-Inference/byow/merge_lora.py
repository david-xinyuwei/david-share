"""Bring your own weights, step 3 on the H100 VM: merge the adapter into the base weights at the safetensors level and
check the result before any upload.

Merge: for every adapter module, W' = W + (alpha / rank) * B @ A in FP32, stored back in the base tensor's dtype (BF16),
in the base model's own shard file under the same tensor name. Every other tensor is copied unchanged. Next to the
shards go only the files Learn lists for a checkpoint ("Deploy your own model weights on managed compute", 16 Dec 2026,
Prepare your model files); chat_template.jinja, preprocessor and video configs, README, LICENSE are left out.

Checks (written to /nvme/run/merge_check.json, exit 1 on a failure):
  1. same shard files, tensor names, shapes and dtypes as the base; non-adapter tensors equal to the base
  2. the non-weight files byte-identical to the base
  3. validation NLL of the merged model (50 rows, same scoring as train_lora.py) next to the adapter's final value
  4. three validation rows answered by the merged model (greedy), next to the adapter's answers

  /nvme/venv/bin/python merge_lora.py
"""
import hashlib
import json
import re
import shutil
import sys
import time
from pathlib import Path

import torch
import transformers
from safetensors import safe_open
from safetensors.torch import load_file, save_file
from transformers import AutoConfig, AutoTokenizer

BASE, AD, OUT, RUN, DATA = Path("/nvme/base"), Path("/nvme/adapter"), Path("/nvme/merged"), Path("/nvme/run"), Path("/nvme/data")
KEEP = {"config.json", "model.safetensors.index.json", "tokenizer.json", "tokenizer.model", "tokenizer_config.json",
        "special_tokens_map.json", "added_tokens.json", "vocab.json", "merges.txt", "generation_config.json"}
t0 = time.time()
res = {"failures": []}


def fail(msg):
    res["failures"].append(msg)
    print("FAIL", msg, flush=True)


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


acfg = json.loads((AD / "adapter_config.json").read_text())
scale = acfg["lora_alpha"] / acfg["r"]
pairs = {}
for k, v in load_file(AD / "adapter_model.safetensors").items():
    m = re.fullmatch(r"base_model\.model\.(.+)\.lora_([AB])\.weight", k)
    if not m:
        sys.exit(f"unexpected adapter tensor {k}")
    pairs.setdefault(m.group(1), {})[m.group(2)] = v
wmap = json.loads((BASE / "model.safetensors.index.json").read_text())["weight_map"]
target = {p + ".weight": p for p in pairs}
missing = [n for n in target if n not in wmap]
if missing:
    print("base tensor names, examples:", [k for k in wmap if ".layers.3." in k][:14])
    sys.exit(f"{len(missing)} adapter modules have no base tensor of the same name, e.g. {missing[:3]}")
res.update(scale=scale, adapter_modules=len(target), rank=acfg["r"], alpha=acfg["lora_alpha"])

# Merge, shard by shard.
OUT.mkdir(parents=True, exist_ok=True)
shards = sorted(set(wmap.values()))
by_shard = {}
for n in target:
    by_shard.setdefault(wmap[n], []).append(n)
changed = total_el = 0
for sh in shards:
    with safe_open(BASE / sh, framework="pt") as f:
        meta = f.metadata()
        ts = {k: f.get_tensor(k) for k in f.keys()}
    for n in by_shard.get(sh, []):
        w = ts[n].cuda()
        a = pairs[target[n]]["A"].to(torch.float32).cuda()
        b = pairs[target[n]]["B"].to(torch.float32).cuda()
        wn = (w.to(torch.float32) + scale * (b @ a)).to(w.dtype)
        changed += int((wn != w).sum())
        total_el += w.numel()
        ts[n] = wn.cpu()
    save_file(ts, OUT / sh, metadata=meta)
    print(f"merged {sh}: {len(by_shard.get(sh, []))} adapter tensors", flush=True)
for p in BASE.iterdir():
    if p.is_file() and p.name in KEEP:
        shutil.copy2(p, OUT / p.name)
res.update(merge_seconds=round(time.time() - t0, 1), target_elements=total_el, target_elements_changed=changed,
           target_elements_changed_share=round(changed / total_el, 4))

# Check 1: structure of every shard; non-adapter tensors equal to the base.
names_checked = equal_other = 0
for sh in shards:
    with safe_open(BASE / sh, framework="pt") as fb, safe_open(OUT / sh, framework="pt") as fm:
        if set(fb.keys()) != set(fm.keys()):
            fail(f"{sh}: tensor names differ")
            continue
        for k in fb.keys():
            tb, tm = fb.get_tensor(k), fm.get_tensor(k)
            names_checked += 1
            if tb.shape != tm.shape or tb.dtype != tm.dtype:
                fail(f"{k}: shape or dtype differs")
            elif k not in target:
                if torch.equal(tb, tm):
                    equal_other += 1
                else:
                    fail(f"{k}: not an adapter tensor but changed")
res.update(tensors_checked=names_checked, non_adapter_tensors_equal=equal_other)

# Check 2: non-weight files, and nothing else in the folder.
files = sorted(p.name for p in OUT.iterdir())
extra = [f for f in files if f not in KEEP and not f.endswith(".safetensors")]
if extra:
    fail(f"files Learn does not list: {extra}")
res["files"] = files
res["non_weight_files_identical"] = {f: sha(OUT / f) == sha(BASE / f) for f in files if not f.endswith(".safetensors")}
if not all(res["non_weight_files_identical"].values()):
    fail("a non-weight file differs from the base")
res["merged_bytes"] = sum((OUT / f).stat().st_size for f in files)

# Checks 3 and 4: the merged model itself.
tok = AutoTokenizer.from_pretrained(BASE)  # merged folder has no chat_template.jinja; Foundry serves the base template too
im_end = tok.convert_tokens_to_ids("<|im_end|>")
pad_id = tok.pad_token_id if tok.pad_token_id is not None else tok.convert_tokens_to_ids("<|endoftext|>")
val = []
for line in (DATA / "gsm8k-validation.jsonl").read_text(encoding="utf-8").splitlines():
    if not line.strip():
        continue
    msgs = json.loads(line)["messages"]
    prompt = tok.apply_chat_template(msgs[:-1], tokenize=False, add_generation_prompt=True, enable_thinking=False)
    full = tok.apply_chat_template(msgs, tokenize=False, enable_thinking=False)
    p_ids, f_ids = tok(prompt, add_special_tokens=False)["input_ids"], tok(full, add_special_tokens=False)["input_ids"]
    labels = [-100] * len(p_ids) + f_ids[len(p_ids):]
    last = max(i for i, t in enumerate(f_ids) if t == im_end)
    labels[last + 1:] = [-100] * (len(labels) - last - 1)
    val.append({"ids": f_ids, "labels": labels, "prompt": prompt})

cfg = AutoConfig.from_pretrained(OUT)
model = getattr(transformers, cfg.architectures[0]).from_pretrained(OUT, dtype=torch.bfloat16, device_map={"": 0}).eval()
s = n = 0.0
with torch.no_grad():
    for i in range(0, len(val), 8):
        rows = val[i:i + 8]
        L = max(len(r["ids"]) for r in rows)
        ids = torch.full((len(rows), L), pad_id, dtype=torch.long)
        lab = torch.full((len(rows), L), -100, dtype=torch.long)
        att = torch.zeros((len(rows), L), dtype=torch.long)
        for j, r in enumerate(rows):
            k = len(r["ids"])
            ids[j, :k], lab[j, :k], att[j, :k] = torch.tensor(r["ids"]), torch.tensor(r["labels"]), 1
        logits = model(input_ids=ids.cuda(), attention_mask=att.cuda()).logits[:, :-1, :].float()
        tgt = lab[:, 1:].cuda()
        s += float(torch.nn.functional.cross_entropy(logits.reshape(-1, logits.size(-1)), tgt.reshape(-1), ignore_index=-100, reduction="sum"))
        n += int((tgt != -100).sum())
train = json.loads((RUN / "train_summary.json").read_text(encoding="utf-8"))
adapter_final = train["val_nll"][str(train["steps"])]
res.update(val_nll_merged=round(s / n, 5), val_nll_adapter_final=adapter_final, val_scored_tokens=int(n),
           val_nll_relative_gap=round(abs(s / n - adapter_final) / adapter_final, 4))
if res["val_nll_relative_gap"] > 0.02:
    fail(f"merged NLL {s / n:.4f} is more than 2% away from the adapter's {adapter_final}")
samples = []
with torch.no_grad():
    for r, ref in zip(val[:3], train["samples"]):
        ids = tok(r["prompt"], return_tensors="pt", add_special_tokens=False).input_ids.cuda()
        out = model.generate(input_ids=ids, max_new_tokens=400, do_sample=False)
        g = tok.decode(out[0, ids.shape[1]:], skip_special_tokens=True)
        samples.append({"merged": g, "adapter": ref["generated"], "same_text": g == ref["generated"]})
res["samples"] = samples
res["seconds"] = round(time.time() - t0, 1)
(RUN / "merge_check.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({k: v for k, v in res.items() if k not in ("samples", "files", "non_weight_files_identical")}), flush=True)
print("MERGE_CHECK", "PASS" if not res["failures"] else "FAIL", flush=True)
sys.exit(1 if res["failures"] else 0)
