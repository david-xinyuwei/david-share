# read_headers.py：不下载权重，只读 safetensors 文件头（每个张量的名字、类型、形状），看“X 位模型”里到底哪些张量是 X 位
# 运行：python read_headers.py   （联网到 huggingface.co；每个文件只读开头的文件头）
import collections
import json
import re
import struct
import urllib.request

MODELS = ["openai/gpt-oss-20b",               # 自称 MXFP4
          "nvidia/DeepSeek-R1-0528-FP4",      # NVIDIA 的 NVFP4
          "Qwen/Qwen3-8B-AWQ",                # INT4（AWQ）
          "Qwen/Qwen3-8B-FP8",               # FP8
          "RedHatAI/Qwen2.5-7B-Instruct-quantized.w8a8",   # 同一个基座的 INT8 W8A8
          "RedHatAI/Qwen2.5-7B-Instruct-FP8-dynamic"]      # 同一个基座的 FP8 W8A8
SIZE = {"BF16": 2, "F16": 2, "F32": 4, "F8_E4M3": 1, "U8": 1, "I8": 1, "I32": 4}


def get(url, rng=None):
    req = urllib.request.Request(url, headers={"Range": rng} if rng else {})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def header(repo, fname):                      # safetensors：前 8 字节是文件头长度，后面紧跟 JSON 文件头
    url = f"https://huggingface.co/{repo}/resolve/main/{fname}"
    n = struct.unpack("<Q", get(url, "bytes=0-7"))[0]
    return json.loads(get(url, f"bytes=8-{7 + n}"))


for repo in MODELS:
    base = f"https://huggingface.co/{repo}/resolve/main/"
    q, where = json.loads(get(base + "config.json")).get("quantization_config"), "config.json"
    if not q:                                 # NVIDIA ModelOpt 把量化配置放在另一个文件
        q, where = json.loads(get(base + "hf_quant_config.json")).get("quantization", {}), "hf_quant_config.json"
    keep = {k: q[k] for k in ("quant_method", "quant_algo", "fmt", "bits", "group_size", "weight_block_size",
                              "activation_scheme", "modules_to_not_convert", "exclude_modules") if k in q}
    print(f"== {repo}\n   {where} 里的量化配置：{json.dumps(keep, ensure_ascii=False)[:300]}")
    for g in (q.get("config_groups") or {}).values():       # compressed-tensors 格式：权重和激活各写一段
        for part in ("weights", "input_activations"):
            p = g.get(part) or {}
            if p:
                print(f"   {part}：{p.get('type')} {p.get('num_bits')} 位，比例尺按 {p.get('strategy')}，"
                      f"{'运行时现算' if p.get('dynamic') else '存在文件里'}")
    if q.get("quant_method") == "compressed-tensors":
        steps = re.findall(r"^\s+(\w+Modifier):", get(base + "recipe.yaml").decode(), re.M)
        print("   recipe.yaml 里的量化步骤：" + "、".join(steps))
    wmap = json.loads(get(base + "model.safetensors.index.json"))["weight_map"]
    moe = [int(m.group(1)) for k in wmap if (m := re.search(r"layers\.(\d+)\.mlp\.experts\.", k))]
    layer = min(moe) if moe else 0           # 第一个带专家的层；没有专家就看第 0 层
    names = [k for k in wmap if f"layers.{layer}." in k]
    hdr = {}
    for fname in sorted({wmap[k] for k in names}):
        hdr.update(header(repo, fname))
    groups = collections.OrderedDict()
    bytes_by_type = collections.Counter()
    for k in names:
        t = hdr[k]
        short = re.sub(r"\.\d+\.", ".*.", k.split(f"layers.{layer}.", 1)[1])   # 专家编号合并成 *
        g = groups.setdefault((short, t["dtype"], tuple(t["shape"])), 0)
        groups[(short, t["dtype"], tuple(t["shape"]))] = g + 1
        n = 1
        for d in t["shape"]:
            n *= d
        bytes_by_type[t["dtype"]] += n * SIZE.get(t["dtype"], 1)
    print(f"   第 {layer} 层（共 {len(names)} 个张量）：")
    for (short, dt, shape), cnt in groups.items():
        print(f"     {short:<46}{dt:<9}{list(shape)}{'  ×' + str(cnt) if cnt > 1 else ''}")
    total = sum(bytes_by_type.values())
    print("   这一层按类型算字节：" + "，".join(f"{dt} {b / 2**20:.1f} MiB（{b / total:.0%}）"
                                         for dt, b in bytes_by_type.most_common()))
