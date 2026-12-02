"""Offline tests: no Azure call, no model call. They import agent/, harness/ and tools/ of this repository."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for folder in ("agent", "harness", "tools"):
    sys.path.insert(0, str(ROOT / folder))
