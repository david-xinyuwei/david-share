#!/usr/bin/env python3
"""Standard-library worked calculations for the Phi Model Family guide.

Recomputes the exact architecture parameter counts, MoE active parameters,
quantization weight-memory estimates, Phi-4 vLLM memory/throughput arithmetic,
and fine-tuning loss summaries from the numbers documented in docs/EXPLANATION.md.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass


GIB = 1024 ** 3
GB = 1000 ** 3


@dataclass(frozen=True)
class MoEArchitectureConfig:
    """Configuration fields taken verbatim from Phi-3.5-MoE-instruct config.json."""

    name: str
    hidden_size: int
    intermediate_size: int
    num_hidden_layers: int
    num_attention_heads: int
    num_key_value_heads: int
    num_local_experts: int
    num_experts_per_tok: int
    vocab_size: int
    tie_word_embeddings: bool = False
    attention_bias: bool = True
    lm_head_bias: bool = True
    layernorm_has_bias: bool = True


PHI_35_MOE_CONFIG = MoEArchitectureConfig(
    name="microsoft/Phi-3.5-MoE-instruct",
    hidden_size=4096,
    intermediate_size=6400,
    num_hidden_layers=32,
    num_attention_heads=32,
    num_key_value_heads=8,
    num_local_experts=16,
    num_experts_per_tok=2,
    vocab_size=32064,
    tie_word_embeddings=False,
    attention_bias=True,
    lm_head_bias=True,
    layernorm_has_bias=True,
)

# Published parameter counts listed in docs/EXPLANATION.md
MODEL_PARAM_COUNTS: dict[str, int] = {
    "microsoft/phi-4": 14_000_000_000,
    "microsoft/Phi-3.5-MoE-instruct": 41_873_153_344,
    "microsoft/Phi-3.5-mini-instruct": 3_820_000_000,
    "microsoft/Phi-3.5-vision-instruct": 4_150_000_000,
}

# Phi-4 pre-training / mid-training data mixture percentages from docs/EXPLANATION.md
PHI4_DATA_MIX_PCT: dict[str, int] = {
    "synthetic_data": 40,
    "web_rewrites": 15,
    "organic_web_data": 15,
    "code_data": 20,
    "targeted_acquisitions": 10,
}

# Verbatim vLLM 4-bit Auto-Round GPTQ log values from docs/EXPLANATION.md
PHI4_VLLM_LOG = {
    "total_gpu_memory_gib": 79.25,
    "gpu_memory_utilization": 0.15,
    "budget_gib_logged": 11.89,
    "weights_gb_logged": 8.5107,
    "weights_gib_logged": 8.51,
    "non_torch_gib": 0.26,
    "activation_peak_gib": 0.94,
    "kv_cache_gib": 2.18,
    "cuda_graph_gib": 0.27,
    "gpu_blocks": 715,
    "cpu_blocks": 1310,
    "max_model_len": 2048,
    "max_concurrency_x": 5.59,
    "batch_size": 7,
    "total_time_s": 4.4306,
    "throughput_req_s_logged": 1.58,
    "tokens_per_sec_logged": 260.01,
    "input_tokens": [7, 18, 11, 6, 27, 23, 12],
    "output_tokens": [7, 128, 194, 23, 104, 461, 131],
}

# Verbatim Phi-3-mini-4k-instruct QLoRA loss table from docs/EXPLANATION.md
PHI3_QLORA_LOSS_LOG = [
    {"step": 100, "training_loss": 1.269000, "validation_loss": 1.282623},
    {"step": 200, "training_loss": 1.170900, "validation_loss": 1.269450},
    {"step": 300, "training_loss": 1.165900, "validation_loss": 1.263883},
    {"step": 400, "training_loss": 1.162900, "validation_loss": 1.262569},
]


def compute_moe_parameter_counts(cfg: MoEArchitectureConfig) -> dict[str, int | float]:
    """Compute exact total and per-token active parameters for a PhiMoE model."""
    if cfg.hidden_size % cfg.num_attention_heads != 0:
        raise ValueError("hidden_size must be divisible by num_attention_heads")
    if cfg.num_experts_per_tok > cfg.num_local_experts:
        raise ValueError("num_experts_per_tok cannot exceed num_local_experts")

    h = cfg.hidden_size
    inter = cfg.intermediate_size
    head_dim = h // cfg.num_attention_heads
    kv_dim = cfg.num_key_value_heads * head_dim

    embed_params = cfg.vocab_size * h
    lm_head_weights = 0 if cfg.tie_word_embeddings else cfg.vocab_size * h
    lm_head_bias = cfg.vocab_size if cfg.lm_head_bias else 0
    lm_head_params = lm_head_weights + lm_head_bias

    # GQA projections: q_proj (H->H), k_proj (H->kv_dim), v_proj (H->kv_dim), o_proj (H->H)
    attn_weights = h * (h + kv_dim + kv_dim + h)
    attn_biases = (h + kv_dim + kv_dim + h) if cfg.attention_bias else 0
    attn_per_layer = attn_weights + attn_biases

    # Router gate: H -> num_local_experts
    router_per_layer = h * cfg.num_local_experts

    # SwiGLU expert MLP: w1 (H->I), w3 (H->I), w2 (I->H)
    single_expert = 3 * h * inter
    experts_total_per_layer = cfg.num_local_experts * single_expert
    experts_active_per_layer = cfg.num_experts_per_tok * single_expert

    # Two norms per layer + final norm (LayerNorm uses weight + bias)
    norm_mult = 2 if cfg.layernorm_has_bias else 1
    norms_per_layer = 2 * norm_mult * h
    final_norm = norm_mult * h

    per_layer_shared = attn_per_layer + router_per_layer + norms_per_layer
    non_layer_shared = embed_params + lm_head_params + final_norm

    total_params = non_layer_shared + cfg.num_hidden_layers * (per_layer_shared + experts_total_per_layer)
    active_params = non_layer_shared + cfg.num_hidden_layers * (per_layer_shared + experts_active_per_layer)

    return {
        "head_dim": head_dim,
        "kv_dim": kv_dim,
        "embed_params": embed_params,
        "lm_head_params": lm_head_params,
        "attn_per_layer": attn_per_layer,
        "router_per_layer": router_per_layer,
        "single_expert_params": single_expert,
        "total_params": total_params,
        "active_params": active_params,
        "total_params_b": round(total_params / 1e9, 2),
        "active_params_b": round(active_params / 1e9, 2),
        "active_fraction": round(active_params / total_params, 4),
    }


def estimate_weight_memory(
    param_count: int,
    bits: int,
    group_size: int | None = None,
    symmetric: bool = True,
    scale_bits: int = 16,
) -> dict[str, float]:
    """Estimate static weight memory with optional group quantization metadata."""
    if param_count <= 0:
        raise ValueError("param_count must be positive")
    if bits not in (2, 3, 4, 8, 16, 32):
        raise ValueError(f"Unsupported bit width: {bits}")
    if group_size is not None and group_size <= 0:
        raise ValueError("group_size must be positive")

    effective_bits = float(bits)
    if group_size is not None and bits < 16:
        meta_bits = scale_bits if symmetric else (scale_bits + bits)
        effective_bits += meta_bits / group_size

    total_bytes = param_count * effective_bits / 8.0
    return {
        "effective_bits_per_param": round(effective_bits, 5),
        "bytes": int(round(total_bytes)),
        "gb_decimal": round(total_bytes / GB, 2),
        "gib_binary": round(total_bytes / GIB, 2),
    }


def verify_phi4_vllm_log() -> dict[str, float | int]:
    """Recompute Phi-4 4-bit vLLM memory budget and batch throughput from logged values."""
    log = PHI4_VLLM_LOG
    budget_computed = round(log["total_gpu_memory_gib"] * log["gpu_memory_utilization"], 2)
    components_sum = round(
        log["weights_gib_logged"]
        + log["non_torch_gib"]
        + log["activation_peak_gib"]
        + log["kv_cache_gib"],
        2,
    )
    input_sum = sum(log["input_tokens"])
    output_sum = sum(log["output_tokens"])
    total_tokens = input_sum + output_sum
    req_per_sec = round(log["batch_size"] / log["total_time_s"], 2)
    tok_per_sec = round(total_tokens / log["total_time_s"], 2)
    return {
        "budget_gib": budget_computed,
        "memory_components_sum_gib": components_sum,
        "input_tokens_sum": input_sum,
        "output_tokens_sum": output_sum,
        "total_tokens": total_tokens,
        "throughput_req_s": req_per_sec,
        "tokens_per_sec": tok_per_sec,
    }


def summarize_finetuning() -> dict[str, object]:
    """Summarize documented data mix, training scale, and QLoRA loss changes."""
    phi3_first = PHI3_QLORA_LOSS_LOG[0]
    phi3_last = PHI3_QLORA_LOSS_LOG[-1]
    return {
        "phi4_data_mix_sum_pct": sum(PHI4_DATA_MIX_PCT.values()),
        "phi4_pretrain_gpu_days": 1920 * 21,
        "phi35_moe_qlora_effective_batch": 1 * 32,
        "phi35_mini_chat_effective_batch": 8 * 4,
        "phi35_mini_code_effective_batch": 32 * 4,
        "phi3_mini_qlora_effective_batch": 64,
        "phi3_train_loss_delta": round(phi3_last["training_loss"] - phi3_first["training_loss"], 6),
        "phi3_val_loss_delta": round(phi3_last["validation_loss"] - phi3_first["validation_loss"], 6),
    }


def build_report() -> dict[str, object]:
    """Assemble all worked examples into one structured dictionary."""
    moe = compute_moe_parameter_counts(PHI_35_MOE_CONFIG)
    memory_table = {
        "phi4_bf16": estimate_weight_memory(MODEL_PARAM_COUNTS["microsoft/phi-4"], bits=16),
        "phi4_int4_autoround_sym_g128": estimate_weight_memory(
            MODEL_PARAM_COUNTS["microsoft/phi-4"], bits=4, group_size=128, symmetric=True
        ),
        "phi35_moe_bf16": estimate_weight_memory(moe["total_params"], bits=16),
        "phi35_moe_int4_awq_g128": estimate_weight_memory(
            moe["total_params"], bits=4, group_size=128, symmetric=False
        ),
        "phi35_mini_bf16": estimate_weight_memory(MODEL_PARAM_COUNTS["microsoft/Phi-3.5-mini-instruct"], bits=16),
        "phi35_mini_int4_awq_g128": estimate_weight_memory(
            MODEL_PARAM_COUNTS["microsoft/Phi-3.5-mini-instruct"], bits=4, group_size=128, symmetric=False
        ),
    }
    return {
        "phi35_moe_config": asdict(PHI_35_MOE_CONFIG),
        "phi35_moe_params": moe,
        "weight_memory": memory_table,
        "phi4_vllm_log": verify_phi4_vllm_log(),
        "finetuning": summarize_finetuning(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Print the full summary as JSON.")
    args = parser.parse_args()

    report = build_report()
    if args.json:
        print(json.dumps(report, indent=2))
        return 0

    moe = report["phi35_moe_params"]
    mem = report["weight_memory"]
    vllm = report["phi4_vllm_log"]
    ft = report["finetuning"]

    print("Phi Model Family — Worked Architecture, Memory & Log Checks")
    print(
        f"Phi-3.5-MoE-instruct: {moe['total_params']:,} total params ({moe['total_params_b']:.2f}B -> 41.9B), "
        f"{moe['active_params']:,} active/token ({moe['active_params_b']:.2f}B -> 6.6B, "
        f"{moe['active_fraction'] * 100:.2f}%)"
    )
    print(
        f"Phi-4 (14B) weights:  BF16 {mem['phi4_bf16']['gb_decimal']:.2f} GB ({mem['phi4_bf16']['gib_binary']:.2f} GiB) | "
        f"INT4 sym g128 ({mem['phi4_int4_autoround_sym_g128']['effective_bits_per_param']} bpp) "
        f"{mem['phi4_int4_autoround_sym_g128']['gb_decimal']:.2f} GB "
        f"({mem['phi4_int4_autoround_sym_g128']['gib_binary']:.2f} GiB) | logged vLLM weights 8.5107 GB"
    )
    print(
        f"Phi-3.5-MoE weights:  BF16 {mem['phi35_moe_bf16']['gb_decimal']:.2f} GB ({mem['phi35_moe_bf16']['gib_binary']:.2f} GiB) | "
        f"INT4 AWQ g128 ({mem['phi35_moe_int4_awq_g128']['effective_bits_per_param']} bpp) "
        f"{mem['phi35_moe_int4_awq_g128']['gb_decimal']:.2f} GB "
        f"({mem['phi35_moe_int4_awq_g128']['gib_binary']:.2f} GiB)"
    )
    print(
        f"Phi-3.5-mini weights: BF16 {mem['phi35_mini_bf16']['gb_decimal']:.2f} GB ({mem['phi35_mini_bf16']['gib_binary']:.2f} GiB) | "
        f"INT4 AWQ g128 {mem['phi35_mini_int4_awq_g128']['gb_decimal']:.2f} GB "
        f"({mem['phi35_mini_int4_awq_g128']['gib_binary']:.2f} GiB)"
    )
    print(
        f"Phi-4 vLLM log check: budget {vllm['budget_gib']:.2f} GiB == sum {vllm['memory_components_sum_gib']:.2f} GiB | "
        f"{vllm['input_tokens_sum']} in + {vllm['output_tokens_sum']} out = {vllm['total_tokens']} tokens in "
        f"{PHI4_VLLM_LOG['total_time_s']} s -> {vllm['tokens_per_sec']:.2f} tokens/sec ({vllm['throughput_req_s']:.2f} req/sec)"
    )
    print(
        f"Fine-tuning checks:   Phi-4 data mix {ft['phi4_data_mix_sum_pct']}% | "
        f"Phi-4 pretrain {ft['phi4_pretrain_gpu_days']:,} GPU-days | "
        f"Phi-3 QLoRA step 100->400 val loss {PHI3_QLORA_LOSS_LOG[0]['validation_loss']:.6f} -> "
        f"{PHI3_QLORA_LOSS_LOG[-1]['validation_loss']:.6f}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
