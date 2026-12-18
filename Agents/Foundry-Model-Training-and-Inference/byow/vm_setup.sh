#!/usr/bin/env bash
# Bring your own weights, step 1 on the H100 VM: local NVMe, Python env, base model at a pinned commit,
# the repo's GSM8K data at its pinned commit. Everything lives on the VM's local NVMe (/nvme), which a deallocation wipes.
set -euo pipefail
if ! mountpoint -q /nvme; then
  sudo mkfs.ext4 -F -q -L byow /dev/nvme0n1
  sudo mkdir -p /nvme
  sudo mount /dev/nvme0n1 /nvme
  sudo chown "$(id -un)":"$(id -gn)" /nvme
fi
mkdir -p /nvme/run /nvme/tools /nvme/cache/tmp /nvme/data
exec > >(tee -a /nvme/run/setup.log) 2>&1
echo "SETUP_START $(date -Is)"
export UV_CACHE_DIR=/nvme/cache/uv HF_HOME=/nvme/cache/hf TMPDIR=/nvme/cache/tmp PIP_CACHE_DIR=/nvme/cache/pip
if [ ! -x /nvme/tools/uv ]; then
  curl -LsSf https://astral.sh/uv/0.14.0/install.sh | env UV_INSTALL_DIR=/nvme/tools UV_NO_MODIFY_PATH=1 sh
fi
[ -d /nvme/venv ] || /nvme/tools/uv venv /nvme/venv --python 3.12
source /nvme/venv/bin/activate
/nvme/tools/uv pip install torch==2.16.0 transformers==5.27.1 peft==0.22.0 accelerate==1.16.0 safetensors==0.8.0 "huggingface_hub[hf_xet]==2.8.0"
echo "STEP pip_done $(date -Is)"
python -c "import torch, transformers, peft; print('torch', torch.__version__, 'cuda', torch.version.cuda, 'gpu', torch.cuda.get_device_name(0)); print('transformers', transformers.__version__, 'peft', peft.__version__)"
/nvme/tools/uv pip install flash-linear-attention==0.6.1 || echo "WARN flash-linear-attention not installed"
echo "STEP fla_done $(date -Is)"

# Data: the repo's pinned commit and SHA-256 (infra/foundry.py DATASET).
C=9ddb5e71f2eee8127b99fa8fba433d0f6593de5a
U=https://raw.githubusercontent.com/microsoft-foundry/fine-tuning/$C/Sample_Datasets/Supervised_Fine_Tuning/Text-GSM8K
curl -fsSL "$U/chat_train.jsonl" -o /nvme/data/gsm8k-train.jsonl
curl -fsSL "$U/chat_validation.jsonl" -o /nvme/data/gsm8k-validation.jsonl
echo "9b6e0d6ffe6cf804e94335f2434706548235c912b5e38e2c67648d2e7c0c3612  /nvme/data/gsm8k-train.jsonl
698d6db7a70ab03ededea14236bb55c38295cf61ab477767d2bc7720c7a16b1d  /nvme/data/gsm8k-validation.jsonl" | sha256sum -c -
wc -l /nvme/data/*.jsonl
echo "STEP data_done $(date -Is)"

export HF_XET_HIGH_PERFORMANCE=1
hf download Qwen/Qwen3.8-27B --revision 37561816e66b5b9153b1b64c10968c18c1e6f4a0 --local-dir /nvme/base --max-workers 32
du -sb /nvme/base
ls /nvme/base
echo "STEP download_done $(date -Is)"
echo "SETUP_END $(date -Is)"
