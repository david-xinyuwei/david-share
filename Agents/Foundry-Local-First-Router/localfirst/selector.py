"""d3.1-nano reads a question on this computer and says how likely the on-device model is to get it wrong."""
from __future__ import annotations

import os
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


class D3Selector:
    def __init__(self, path: str | Path, threads: int | None = None):
        # The package is read from disk only: nothing about a question leaves the computer while it is being judged.
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        # Without these the library prints a progress bar and notes about missing GPU kernels in the middle of the first answer.
        os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
        os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
        import torch
        from transformers import AutoModel

        if threads:
            torch.set_num_threads(threads)
        # trust_remote_code runs the Python files of the downloaded package; tools/get_selector.py pins their revision.
        self._model = AutoModel.from_pretrained(str(path), trust_remote_code=True)
        self.on_gpu = torch.cuda.is_available()
        if not self.on_gpu:
            # Most CPUs only emulate BF16, the format the weights ship in. FP32 needs twice the memory and is several times faster.
            self._model.runtime.backbone.float()

    def p_cloud(self, question: str) -> float:
        answer = self._model.system_one(state=question, questions={"place": QUESTION})["answers"]["place"]
        if "error" in answer:
            raise RuntimeError(f"the selector could not judge this question: {answer['error']}")
        return float(answer["probabilities"][CLOUD])
