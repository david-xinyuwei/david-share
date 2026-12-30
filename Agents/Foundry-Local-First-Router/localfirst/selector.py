"""d3.1-nano reads a question on this computer and says how likely the on-device model is to get it wrong."""
from __future__ import annotations

import contextlib
import io
import json
import os
import signal
import subprocess
import sys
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


def calculate_in_fp32(backbone) -> None:
    """For a CPU. Most CPUs only emulate BF16, the format the weights ship in, and are several times faster in FP32. All weights in
    FP32 would take twice the memory, so they stay in BF16 and every layer converts its own while it runs. The scores are the same."""
    from torch import nn

    class Linear(nn.Linear):
        def forward(self, x):
            return nn.functional.linear(x, self.weight.float(), None if self.bias is None else self.bias.float())

    class Embedding(nn.Embedding):
        def forward(self, ids):
            return super().forward(ids).float()

    backbone.visual = None  # the part that reads pictures
    for module in backbone.modules():
        if type(module) in (nn.Linear, nn.Embedding):
            module.__class__ = Linear if type(module) is nn.Linear else Embedding
        else:
            for tensor in (*module.parameters(recurse=False), *module.buffers(recurse=False)):
                if tensor.is_floating_point():
                    tensor.data = tensor.data.float()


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
            sys.path.insert(0, str(path))
            from d3q.load import load_d3

            # This package draws two progress bars and prints notes that need no action. A failure still arrives as an exception.
            with contextlib.redirect_stderr(io.StringIO()):
                self._model = load_d3(str(path), device="cuda:0")
                self.p_cloud("warm-up")  # the first reading compiles the GPU kernels, which takes a few seconds
            return
        from transformers import AutoModel

        self._model = AutoModel.from_pretrained(str(path), trust_remote_code=True)
        if not self.on_gpu:
            calculate_in_fp32(self._model.runtime.backbone)

    def p_cloud(self, question: str) -> float:
        answers = self._model.system_one(state=question, questions=self._questions)["answers"].values()
        for answer in answers:
            if "error" in answer:
                raise RuntimeError(f"the selector could not judge this question: {answer['error']}")
        return sum(float(answer["probabilities"][CLOUD]) for answer in answers) / len(answers)


class SelectorProcess:
    """D3Selector in a process of its own, which starts loading at once. The on-device model can load at the same time, and Windows
    shows what the selector takes by itself. The two processes talk through pipes; no port is opened."""

    def __init__(self, path: str | Path, both_orders: bool = False):
        package = str(Path(__file__).resolve().parent.parent)
        paths = os.pathsep.join(filter(None, (package, os.environ.get("PYTHONPATH"))))
        self._process = subprocess.Popen(
            [sys.executable, "-m", "localfirst.selector", str(path), *(["--both-orders"] if both_orders else [])],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env={**os.environ, "PYTHONPATH": paths},
        )
        self._loaded = False

    def _next(self) -> dict:
        line = self._process.stdout.readline()
        reply = json.loads(line) if line else {"error": "the selector process has ended"}
        if "error" in reply:
            raise RuntimeError(reply["error"])
        return reply

    def wait_until_loaded(self) -> None:
        if not self._loaded:
            self._next()
            self._loaded = True

    def p_cloud(self, question: str) -> float:
        self.wait_until_loaded()
        self._process.stdin.write(json.dumps(question) + "\n")
        self._process.stdin.flush()
        return self._next()["p_cloud"]

    def close(self) -> None:
        with contextlib.suppress(OSError):
            self._process.stdin.close()  # the process ends when there is nothing more to read
        try:
            self._process.wait(10)
        except subprocess.TimeoutExpired:
            self._process.kill()
        self._process.stdout.close()


def serve(path: str, both_orders: bool) -> None:
    """The other end of the pipes: one JSON line per question, one per score."""
    replies, sys.stdout = sys.stdout, sys.stderr  # what a library prints must not mix with the scores
    signal.signal(signal.SIGINT, signal.SIG_IGN)  # Ctrl+C is for the program that asks; it closes the pipe

    def reply(**message) -> None:
        print(json.dumps(message), file=replies, flush=True)

    try:
        selector = D3Selector(path, both_orders=both_orders)
    except Exception as error:
        return reply(error=f"the selector could not be loaded: {error}")
    reply(loaded=True)
    for line in sys.stdin:
        try:
            reply(p_cloud=selector.p_cloud(json.loads(line)))
        except Exception as error:
            reply(error=str(error))


if __name__ == "__main__":
    serve(sys.argv[1], "--both-orders" in sys.argv[2:])
