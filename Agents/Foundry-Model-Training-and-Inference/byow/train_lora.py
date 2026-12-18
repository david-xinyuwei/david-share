"""Bring your own weights, step 2 on the H100 VM: train a LoRA adapter on Qwen3.8-27B outside Foundry.

Same data and settings as the repo's Programmed Training run (adapter B): the repo's GSM8K chat data
(449 training rows, 50 validation rows), LoRA rank 32 / alpha 32 on q, k, v, o, gate, up, down_proj of the language
model, batch 16, 2 epochs = 56 optimizer steps (the 1 row left over each epoch is dropped), learning rate 1e-4 falling
linearly to 0, Adam betas (0.9, 0.95), seed 42, loss on the answer tokens only. The prompt is the base model's own chat
template with enable_thinking=False, so the empty think block belongs to the prompt and carries no loss.

  /nvme/venv/bin/python train_lora.py [--micro 8]

Writes /nvme/adapter (PEFT), /nvme/run/train_log.jsonl (one line per step) and /nvme/run/train_summary.json.
"""
import argparse
import hashlib
import json
import random
import time
from pathlib import Path

import peft
import torch
import transformers
from peft import LoraConfig, get_peft_model
from transformers import AutoConfig, AutoTokenizer

BASE, DATA, OUT, RUN = Path("/nvme/base"), Path("/nvme/data"), Path("/nvme/adapter"), Path("/nvme/run")
RANK, ALPHA, BATCH, EPOCHS, LR, SEED = 32, 32, 16, 2, 1e-4, 42
TARGETS = r".*language_model.*\.(q_proj|k_proj|v_proj|o_proj|gate_proj|up_proj|down_proj)"

ap = argparse.ArgumentParser()
ap.add_argument("--micro", type=int, default=8, help="rows per forward pass; BATCH must be a multiple")
args = ap.parse_args()
assert BATCH % args.micro == 0

random.seed(SEED)
torch.manual_seed(SEED)
RUN.mkdir(parents=True, exist_ok=True)
log = (RUN / "train_log.jsonl").open("w", encoding="utf-8")
t0 = time.time()


def note(**kw):
    kw["t"] = round(time.time() - t0, 1)
    log.write(json.dumps(kw) + "\n")
    log.flush()
    print(json.dumps(kw), flush=True)


tok = AutoTokenizer.from_pretrained(BASE)
im_end = tok.convert_tokens_to_ids("<|im_end|>")
pad_id = tok.pad_token_id if tok.pad_token_id is not None else tok.convert_tokens_to_ids("<|endoftext|>")


def encode(row):
    msgs = row["messages"]
    assert msgs[-1]["role"] == "assistant"
    prompt = tok.apply_chat_template(msgs[:-1], tokenize=False, add_generation_prompt=True, enable_thinking=False)
    full = tok.apply_chat_template(msgs, tokenize=False, enable_thinking=False)
    assert full.startswith(prompt), "chat template: full conversation does not start with the generation prompt"
    p_ids = tok(prompt, add_special_tokens=False)["input_ids"]
    f_ids = tok(full, add_special_tokens=False)["input_ids"]
    assert f_ids[: len(p_ids)] == p_ids, "tokenization of the prompt differs inside the full conversation"
    labels = [-100] * len(p_ids) + f_ids[len(p_ids):]
    last = max(i for i, t in enumerate(f_ids) if t == im_end)
    labels[last + 1:] = [-100] * (len(labels) - last - 1)  # the newline after <|im_end|> is not part of the answer
    return {"ids": f_ids, "labels": labels, "prompt_text": prompt, "answer": msgs[-1]["content"]}


def load(name):
    raw = (DATA / name).read_bytes()
    rows = [json.loads(x) for x in raw.decode("utf-8").splitlines() if x.strip()]
    return [encode(r) for r in rows], hashlib.sha256(raw).hexdigest()


train, train_sha = load("gsm8k-train.jsonl")
val, val_sha = load("gsm8k-validation.jsonl")
note(event="data", train_rows=len(train), val_rows=len(val), train_sha256=train_sha, val_sha256=val_sha,
     val_scored_tokens=sum(sum(1 for x in r["labels"] if x != -100) for r in val),
     max_len=max(len(r["ids"]) for r in train + val))

cfg = AutoConfig.from_pretrained(BASE)
cls = getattr(transformers, cfg.architectures[0])
model = cls.from_pretrained(BASE, dtype=torch.bfloat16, device_map={"": 0})
model.config.use_cache = False
lcfg = LoraConfig(r=RANK, lora_alpha=ALPHA, lora_dropout=0.0, bias="none", target_modules=TARGETS)
model = get_peft_model(model, lcfg)
model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
model.enable_input_require_grads()
trainable = [p for p in model.parameters() if p.requires_grad]
targets = sorted({n.split(".lora_")[0] for n, _ in model.named_parameters() if ".lora_A." in n})
note(event="model", cls=cls.__name__, trainable_params=sum(p.numel() for p in trainable), lora_modules=len(targets),
     lora_module_examples=targets[:3] + targets[-2:], torch=torch.__version__, cuda=torch.version.cuda,
     transformers=transformers.__version__, peft=peft.__version__, gpu=torch.cuda.get_device_name(0))


def batches(rows, size):
    for i in range(0, len(rows), size):
        yield rows[i:i + size]


def tensors(rows):
    n = max(len(r["ids"]) for r in rows)
    ids = torch.full((len(rows), n), pad_id, dtype=torch.long)
    lab = torch.full((len(rows), n), -100, dtype=torch.long)
    att = torch.zeros((len(rows), n), dtype=torch.long)
    for i, r in enumerate(rows):
        k = len(r["ids"])
        ids[i, :k] = torch.tensor(r["ids"])
        lab[i, :k] = torch.tensor(r["labels"])
        att[i, :k] = 1
    return ids.cuda(), lab.cuda(), att.cuda()


def token_ce_sum(rows):
    ids, lab, att = tensors(rows)
    logits = model(input_ids=ids, attention_mask=att).logits[:, :-1, :].float()
    tgt = lab[:, 1:]
    return torch.nn.functional.cross_entropy(logits.reshape(-1, logits.size(-1)), tgt.reshape(-1),
                                             ignore_index=-100, reduction="sum"), int((tgt != -100).sum())


@torch.no_grad()
def val_nll(step):
    model.eval()
    s, n = 0.0, 0
    for b in batches(val, args.micro):
        ce, k = token_ce_sum(b)
        s, n = s + float(ce), n + k
    model.train()
    note(event="val", step=step, nll=round(s / n, 5), scored_tokens=n)
    return s / n


opt = torch.optim.AdamW(trainable, lr=LR, betas=(0.9, 0.95), eps=1e-8, weight_decay=0.0)
steps_per_epoch = len(train) // BATCH
total = steps_per_epoch * EPOCHS
model.train()
vals = {0: val_nll(0)}
step = 0
for epoch in range(EPOCHS):
    order = list(range(len(train)))
    random.Random(SEED + epoch).shuffle(order)
    for s in range(steps_per_epoch):
        rows = [train[i] for i in order[s * BATCH:(s + 1) * BATCH]]
        n_tok = sum(sum(1 for x in r["labels"] if x != -100) for r in rows)
        lr = LR * (1 - step / total)
        for g in opt.param_groups:
            g["lr"] = lr
        ts = time.time()
        loss_sum = 0.0
        for mb in batches(rows, args.micro):
            ce, _ = token_ce_sum(mb)
            (ce / n_tok).backward()
            loss_sum += float(ce)
        gn = float(torch.nn.utils.clip_grad_norm_(trainable, float("inf")))
        opt.step()
        opt.zero_grad(set_to_none=True)
        step += 1
        note(event="step", step=step, epoch=epoch + 1, loss=round(loss_sum / n_tok, 5), lr=lr, grad_norm=round(gn, 4),
             tokens=n_tok, seconds=round(time.time() - ts, 2), peak_gb=round(torch.cuda.max_memory_allocated() / 2**30, 1))
    vals[step] = val_nll(step)

OUT.mkdir(parents=True, exist_ok=True)
model.save_pretrained(OUT)

# Three validation rows answered by the adapter on this VM, before any merge.
model.eval()
model.config.use_cache = True
samples = []
for r in val[:3]:
    ids = tok(r["prompt_text"], return_tensors="pt", add_special_tokens=False).input_ids.cuda()
    with torch.no_grad():
        out = model.generate(input_ids=ids, max_new_tokens=400, do_sample=False)
    samples.append({"answer_reference": r["answer"][-60:], "generated": tok.decode(out[0, ids.shape[1]:], skip_special_tokens=True)})
summary = {
    "base": str(BASE), "hf_commit": "37561816e66b5b9153b1b64c10968c18c1e6f4a0", "train_sha256": train_sha, "val_sha256": val_sha,
    "rank": RANK, "alpha": ALPHA, "batch": BATCH, "micro": args.micro, "epochs": EPOCHS, "steps": total, "lr": LR,
    "betas": [0.9, 0.95], "seed": SEED, "target_regex": TARGETS, "lora_modules": len(targets),
    "val_nll": {str(k): round(v, 5) for k, v in vals.items()}, "wall_seconds": round(time.time() - t0, 1),
    "peak_gb": round(torch.cuda.max_memory_allocated() / 2**30, 1), "samples": samples,
    "versions": {"torch": torch.__version__, "cuda": torch.version.cuda, "transformers": transformers.__version__, "peft": peft.__version__},
}
(RUN / "train_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
note(event="done", val_nll=summary["val_nll"], wall_seconds=summary["wall_seconds"])
print("TRAIN_DONE", flush=True)
