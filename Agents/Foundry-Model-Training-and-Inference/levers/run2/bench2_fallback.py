"""Plans C and A-H200 again without H200: at 17:47 the three H200 deployments of bench2.py were still "Creating" after
40 minutes (no capacity), so they were never measured. Same measurements as bench2.py, other GPUs:
  C  Qwen3.6-27B vs Qwen3.6-27B-FP8 on 1 x H100 (the two templates also differ in max_num_seqs 256/512 and
     max_num_batched_tokens default/16384) and on 1 x A100 (the two templates differ only in the image revision).
  A  Qwen3.8-27B on the 2 x A100 template (tensor parallel 2, MTP 2 draft tokens): the three sampling settings.
Deployments are named abd-* so this run does not touch the abc-* deployments that are still being created.

  py -3.13 bench2_fallback.py preflight|run|status|stop <run dir>
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench2 as b2  # noqa: E402

b2.b.PREFIX = "abd-"
Q36, Q36F = ("qwen--qwen3.6-27b", "6"), ("qwen--qwen3.6-27b-fp8", "12")
b2.UNITS = [
    {"id": "c-bf16-h100", "deployment": "abd-c-q36-bf16-h100", "model": Q36, "template": "qwen--qwen3-6-27b--256k-max256seqs-nvidia-h100",
     "accelerator": "H100_80GB", "gpusPerInstance": 1, "instances": 1, "test": "quant"},
    {"id": "c-fp8-h100", "deployment": "abd-c-q36-fp8-h100", "model": Q36F, "template": "qwen--qwen3-6-27b-fp8--256k-nvidia-h100",
     "accelerator": "H100_80GB", "gpusPerInstance": 1, "instances": 1, "test": "quant"},
    {"id": "c-bf16-a100", "deployment": "abd-c-q36-bf16-a100", "model": Q36, "template": "qwen--qwen3-6-27b--256k-max256seqs-nvidia-a100",
     "accelerator": "A100_80GB", "gpusPerInstance": 1, "instances": 1, "test": "quant"},
    {"id": "c-fp8-a100", "deployment": "abd-c-q36-fp8-a100", "model": Q36F, "template": "qwen--qwen3-6-27b-fp8--256k-nvidia-a100",
     "accelerator": "A100_80GB", "gpusPerInstance": 1, "instances": 1, "test": "quant"},
    {"id": "a-2xa100", "deployment": "abd-a-2xa100", "model": b2.Q38, "template": "qwen--qwen3-8-27b--256k-nvidia-2xa100",
     "accelerator": "A100_80GB", "gpusPerInstance": 2, "instances": 1, "test": "sampling"},
]

if __name__ == "__main__":
    b2.f.main_guard(b2.main)
