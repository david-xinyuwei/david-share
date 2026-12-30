"""Download a selector at the revision this repository was tested with: d3.1-nano (4.5 GB), its INT4 version for an NVIDIA GPU with
4 to 6 GB (2.5 GB), or the smaller d3-lite (1.7 GB)."""
from __future__ import annotations

import argparse
from pathlib import Path

REVISIONS = {
    "d3.1-nano": "b7b1be1c6856c965d8ace1efee278669ac815599",
    "d3.1-nano-INT4": "ceb23c154a2c79d4b11b420a3b1201c3ca801451",
    "d3-lite": "6c01fba14e74f63b70e1ef442b0b6d1b934339d5",
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", choices=REVISIONS, default="d3.1-nano")
    parser.add_argument("--to", type=Path, required=True)
    args = parser.parse_args()
    from huggingface_hub import snapshot_download

    # The pictures and the video in the repository are examples for its web page; the package does not read them.
    revision = REVISIONS[args.model]
    snapshot_download(f"vllm-sr/{args.model}", revision=revision, local_dir=args.to, ignore_patterns=["assets/*", ".eval_results/*"])
    print(f"vllm-sr/{args.model} at {revision[:8]} is in {args.to}")


if __name__ == "__main__":
    main()
