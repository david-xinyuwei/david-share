# 只下载千问2.5-7B（Qwen/Qwen2.5-7B-Instruct）第 0 层的权重，和「我爱中国」用到的那几行词向量，存成 layer0.safetensors
# 运行：python3 fetch_layer0.py          （按 HTTP Range 只取要用的字节，约 466 MB）
import json
import struct
import urllib.request

import torch
from safetensors.torch import save_file
from transformers import AutoTokenizer

REPO, REV = "Qwen/Qwen2.5-7B-Instruct", "a09a35458c702b33eeacc393d103063234e8bc28"
URL = f"https://huggingface.co/{REPO}/resolve/{REV}/"


def get(name, start=None, end=None):
    req = urllib.request.Request(URL + name)
    if start is not None:
        req.add_header("Range", f"bytes={start}-{end}")
    with urllib.request.urlopen(req, timeout=600) as r:
        return r.read()


ids = AutoTokenizer.from_pretrained(REPO, revision=REV)("我爱中国").input_ids
index = json.loads(get("model.safetensors.index.json"))["weight_map"]
want = [k for k in index if k.startswith("model.layers.0.")] + ["model.embed_tokens.weight"]
out = {}
for shard in sorted({index[k] for k in want}):
    n = struct.unpack("<Q", get(shard, 0, 7))[0]  # safetensors 文件开头 8 个字节 = 文件头的长度
    head = json.loads(get(shard, 8, 7 + n))
    for k in (k for k in want if index[k] == shard):
        assert head[k]["dtype"] == "BF16", head[k]["dtype"]
        shape, (s, e) = head[k]["shape"], head[k]["data_offsets"]
        if k == "model.embed_tokens.weight":  # 词向量表 152064 行，只取这句话用到的行
            row = shape[1] * 2
            for i in sorted(set(ids)):
                b = get(shard, 8 + n + s + i * row, 8 + n + s + (i + 1) * row - 1)
                out[f"embed.{i}"] = torch.frombuffer(bytearray(b), dtype=torch.bfloat16).clone()
            print(k, shape, "只取第", sorted(set(ids)), "行")
        else:
            out[k] = torch.frombuffer(bytearray(get(shard, 8 + n + s, 7 + n + e)), dtype=torch.bfloat16).view(shape).clone()
            print(k, shape)
save_file(out, "layer0.safetensors")
print("tokens", ids, "saved", len(out), "tensors to layer0.safetensors")
