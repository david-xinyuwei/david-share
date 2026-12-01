"""Offline tests: no Azure call, no model call. They import app/ and tools/ of this repository."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for folder in ("app", "tools"):
    sys.path.insert(0, str(ROOT / folder))
