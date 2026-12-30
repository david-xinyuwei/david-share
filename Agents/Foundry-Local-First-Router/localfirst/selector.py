"""d3.1-nano reads a question on this computer and says how likely the on-device model is to get it wrong."""
from __future__ import annotations

import os
import sys
import warnings
from pathlib import Path

ON_DEVICE, CLOUD = "on_device", "cloud"

# The cut-off in config.py belongs to exactly this wording. Change a word here and tools/calibrate.py has to choose it again.
QUESTION = {
    "type": "choice",
    "instructions": (
        "Pick the cheapest place that will still answer this request correctly. A wrong answer costs more than the extra "
        "wait, so if a quick answer is likely to be wrong, choose cloud."
    ),
    "criteria": {
        ON_DEVICE: (
            "A small model on this computer with no extended reasoning: free, private and fast. Suitable for look-ups, "
            "short rewrites, extraction, formatting, simple classification and one-step questions."
        ),
        CLOUD: (
            "A large reasoning model in the cloud: paid and slower. Suitable for multi-step analysis, calculations, tricky "
            "or adversarial questions, and anything where a quick answer is likely to be wrong."
        ),
    },
}



def asked(both_orders: bool) -> dict:
    """The question about the place; with both_orders a second time with the two places in the other order."""
    turned = {**QUESTION, "criteria": dict(reversed(QUESTION["criteria"].items()))}
    return {"place": QUESTION, "turned": turned} if both_orders else {"place": QUESTION}


class D3Selector:
    def __init__(self, path: str | Path, threads: int | None = None, both_orders: bool = False):
        """both_orders asks with the two places in either order and averages. d3-lite needs that; d3.1-nano gains about one point."""
        # The package is read from disk only: nothing about a question leaves the computer while it is being judged.
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        # On a GPU Transformers would otherwise fetch extra kernels from Hugging Face, and stop because the line above forbids it.
        os.environ.setdefault("USE_HUB_KERNELS", "NO")
        # Without these the library prints a progress bar and notes about missing GPU kernels in the middle of the first answer.
        os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
        os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
        import torch

        if threads:
            torch.set_num_threads(threads)
        self._questions = asked(both_orders)
        self.on_gpu = torch.cuda.is_available()
        # Either way the Python files of the downloaded package run here; tools/get_selector.py pins their revision.
        if Path(path, "d3q").is_dir():
            if not self.on_gpu:
                raise RuntimeError(f"{Path(path).name} needs an NVIDIA GPU. Without one, use d3.1-nano or d3-lite.")
            # Two progress bars and two notes that need no action would otherwise land between the user's question and the answer.
            os.environ.setdefault("TQDM_DISABLE", "1")
            os.environ.setdefault("TRITON_DEFAULT_FP_FUSION", "1")
            sys.path.insert(0, str(path))
            from d3q.load import load_d3

            with warnings.catch_warnings():
                warnings.filterwarnings("ignore", message=".*quantization_config.*")
                self._model = load_d3(str(path), device="cuda:0")
            self.p_cloud("warm-up")  # the first reading compiles the GPU kernels, which takes a few seconds
            return
        from transformers import AutoModel

        self._model = AutoModel.from_pretrained(str(path), trust_remote_code=True)
        if not self.on_gpu:
            # Most CPUs only emulate BF16, the format the weights ship in. FP32 needs twice the memory and is several times faster.
            self._model.runtime.backbone.float()

    def p_cloud(self, question: str) -> float:
        answers = self._model.system_one(state=question, questions=self._questions)["answers"].values()
        for answer in answers:
            if "error" in answer:
                raise RuntimeError(f"the selector could not judge this question: {answer['error']}")
        return sum(float(answer["probabilities"][CLOUD]) for answer in answers) / len(answers)
