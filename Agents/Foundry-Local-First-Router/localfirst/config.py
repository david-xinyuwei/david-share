"""Settings live in ~/.foundry-local-first-router/config.json, written by infra/up.ps1. There is no secret in the file."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, fields
from pathlib import Path

HOME = Path(os.environ.get("LOCAL_FIRST_HOME") or Path.home() / ".foundry-local-first-router")


@dataclass(frozen=True)
class Config:
    cloud_endpoint: str
    cloud_deployment: str
    selector_path: str = str(HOME / "d3.1-nano")
    on_device_model: str = "qwen3.5-4b-generic-cpu:3"  # the version all results are from; "qwen3.5-4b" lets Foundry Local choose
    context_tokens: int = 8192  # question and answer together; 8,192 more take about 0.5 GB more memory
    cutoff: float = 0.18  # chosen by tools/calibrate.py for that model, data/questions.jsonl and the wording in selector.py
    cloud_effort: str = "medium"
    selector_both_orders: bool = False  # true for d3-lite: see docs/MODELS.md; the cut-off has to be chosen again


def load_config(path: Path | None = None) -> Config:
    path = path or HOME / "config.json"
    if not path.is_file():
        raise SystemExit(f"{path} does not exist. Run infra/up.ps1 first.")
    values = json.loads(path.read_text(encoding="utf-8-sig"))
    unknown = set(values) - {f.name for f in fields(Config)}
    if unknown:
        raise SystemExit(f"{path} has settings this version does not know: {', '.join(sorted(unknown))}")
    try:
        return Config(**values)
    except TypeError as error:
        raise SystemExit(f"{path}: {error}. Run infra/up.ps1 again.") from None
