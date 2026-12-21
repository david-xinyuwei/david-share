# model_parts.py：同一个千问3-8B 的四个 4 位版本（INT4：千问官方 AWQ、Red Hat w4a16；NVFP4：NVIDIA、Red Hat），
# 加 NVIDIA 的 DeepSeek-R1-0528 NVFP4 版，按部件看各存成什么：线性层权重、线性层的输入（激活）、KV cache、
# embedding / lm_head / norm / router；再看不压的部分占文件多少
# 只读 huggingface.co 上的配置文件和 safetensors 文件头，不下载权重
# 运行：python model_parts.py   （联网，读约 10 MB）
import collections
import functools
import json
import math
import struct
import urllib.error
import urllib.request

HF = "https://huggingface.co"
BYTES = {"BF16": 2, "F16": 2, "F32": 4, "I64": 8, "I32": 4, "U8": 1, "I8": 1, "F8_E4M3": 1}
VALUES = {"I32": 8, "U8": 2}  # 线性层权重：一个 I32 装 8 个 4 位数，一个 U8 装 2 个；BF16 一个就是一个


def get(url, rng=None):
    req = urllib.request.Request(url, headers={"Range": rng} if rng else {})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def get_json(repo, file):
    try:
        return json.loads(get(f"{HF}/{repo}/resolve/main/{file}"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


@functools.lru_cache(maxsize=None)
def header(repo, file):
    url = f"{HF}/{repo}/resolve/main/{file}"
    n = struct.unpack("<Q", get(url, "bytes=0-7"))[0]
    h = json.loads(get(url, f"bytes=8-{7 + n}"))
    h.pop("__metadata__", None)
    return h


def weight_map(repo):
    idx = get_json(repo, "model.safetensors.index.json")
    if idx:
        return idx["weight_map"]
    return {n: "model.safetensors" for n in header(repo, "model.safetensors")}


def part(name):
    rules = (("embed_tokens", "embedding"), ("lm_head", "lm_head"), ("norm", "norm"), ("mlp.gate.", "router"),
             ("k_scale", "KV cache 比例尺"), ("v_scale", "KV cache 比例尺"), ("input_", "激活比例尺"),
             ("pre_quant_scale", "激活比例尺"), ("scale", "权重的比例尺、零点等"), ("zero", "权重的比例尺、零点等"),
             ("g_idx", "权重的比例尺、零点等"), ("weight_shape", "权重的比例尺、零点等"),
             ("self_attn", "注意力投影"), ("mlp", "MLP / 专家"))
    return next((label for key, label in rules if key in name), "其他")


def brief(q):
    if not q:
        return "无"
    out = []
    if "config_groups" in q:  # Red Hat 用的 compressed-tensors 格式
        out.append(f"format {q.get('format')}")
        for g in q["config_groups"].values():
            w, a = g.get("weights") or {}, g.get("input_activations")
            act = (f"{a.get('type')} {a.get('num_bits')} 位，{a.get('strategy')}，group {a.get('group_size')}，dynamic {a.get('dynamic')}"
                   if a else "不量化")
            out.append(f"{g.get('targets')} 权重 {w.get('type')} {w.get('num_bits')} 位，{w.get('strategy')}，group {w.get('group_size')}，"
                       f"symmetric {w.get('symmetric')}；激活 {act}")
        out.append(f"ignore {q.get('ignore')}")
    for k in ("quant_method", "quant_algo", "bits", "group_size", "zero_point", "pre_quant_scale", "modules_to_not_convert",
              "exclude_modules"):
        if k in q:
            v = q[k]
            if isinstance(v, list) and len(v) > 6:
                attn = [e for e in v if e.endswith("self_attn*")]
                v = f"{len(attn)} 层的 self_attn + {[e for e in v if e not in attn]}"
            out.append(f"{k} {v}")
    out.append(f"KV cache {q.get('kv_cache_quant_algo', q.get('kv_cache_scheme', '（没写）'))}")
    return "；".join(out)


def show(repo, label, layer, whole=True):
    cfg = get_json(repo, "config.json")
    hq = get_json(repo, "hf_quant_config.json")
    q = (hq or {}).get("quantization") or cfg.get("quantization_config")
    wmap = weight_map(repo)
    print(f"== {repo}（{label}）")
    print(f"   量化配置：{brief(q)}；config 里 torch_dtype {cfg.get('torch_dtype')}")
    if "num_nextn_predict_layers" in cfg:
        print(f"   config：num_hidden_layers {cfg['num_hidden_layers']}（第 0–{cfg['num_hidden_layers'] - 1} 层），"
              f"num_nextn_predict_layers {cfg['num_nextn_predict_layers']}，first_k_dense_replace {cfg.get('first_k_dense_replace')}")
    pre = f"model.layers.{layer}."
    one = collections.defaultdict(collections.Counter)
    for f in sorted({f for n, f in wmap.items() if n.startswith(pre)}):
        for n, t in header(repo, f).items():
            if n.startswith(pre):
                one[part(n[len(pre):])][t["dtype"]] += 1
    print(f"   第 {layer} 层按部件数张量（类型：个数）：" + "；".join(f"{p} {dict(c)}" for p, c in sorted(one.items())))
    if whole:
        by = collections.defaultdict(collections.Counter)
        for f in sorted(set(wmap.values())):
            for n, t in header(repo, f).items():
                by[part(n)][t["dtype"]] += BYTES[t["dtype"]] * math.prod(t["shape"])
        total = sum(sum(c.values()) for c in by.values())
        print("   全模型按部件（GB，占全部张量字节，类型）：" + "；".join(
            f"{p} {sum(c.values()) / 1e9:.3f}（{sum(c.values()) / total:.1%}，{'/'.join(sorted(c))}）"
            for p, c in sorted(by.items(), key=lambda kv: -sum(kv[1].values()))) + f"；共 {total / 1e9:.2f}")
        lin = by["注意力投影"] + by["MLP / 专家"]
        values = sum(v // BYTES[d] * VALUES.get(d, 1) for d, v in lin.items())
        bits = (sum(lin.values()) + sum(by["权重的比例尺、零点等"].values())) * 8 / values
        keep = sum(sum(by[p].values()) for p in ("embedding", "lm_head", "norm"))
        print(f"   线性层权重 {values / 1e9:.3f}B 个，算上比例尺和零点平均每个 {bits:.3f} 位；"
              f"不压的 embedding + lm_head + norm 共 {keep / 1e9:.2f} GB，占 {keep / total:.0%}")
    else:
        j = json.loads(get(f"{HF}/api/models/{repo}?blobs=true"))
        total = sum(s.get("size") or 0 for s in j["siblings"] if s["rfilename"].endswith(".safetensors"))
        p = j["safetensors"]["parameters"]
        print(f"   文件共 {total / 1e9:.2f} GB；4 位的值 {p.get('U8', 0) * 2:,} 个（U8 一字节装两个），E4M3 比例尺 {p.get('F8_E4M3', 0):,} 个，"
              f"BF16 元素 {p.get('BF16', 0):,} 个，占 {p.get('BF16', 0) * 2 / 1e9:.2f} GB（文件的 {p.get('BF16', 0) * 2 / total:.0%}）")


show("Qwen/Qwen3-8B-AWQ", "INT4，千问官方，AWQ", 0)
show("RedHatAI/Qwen3-8B-quantized.w4a16", "INT4，Red Hat", 0)
show("nvidia/Qwen3-8B-NVFP4", "NVFP4，NVIDIA", 0)
show("RedHatAI/Qwen3-8B-NVFP4", "NVFP4，Red Hat", 0)
show("nvidia/DeepSeek-R1-0528-FP4", "NVFP4，NVIDIA，671B 的 MoE，第 3 层起是专家层", 3, whole=False)
