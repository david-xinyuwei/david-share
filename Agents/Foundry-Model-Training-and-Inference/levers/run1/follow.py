"""Prints new lines of run.log until a marker appears, the run is DONE or `minutes` pass. Usage: follow.py <run dir> <minutes> [marker ...]"""
import json
import sys
import time
from pathlib import Path

run_dir, minutes, markers = Path(sys.argv[1]), float(sys.argv[2]), [m.lower() for m in sys.argv[3:]]
log, offset_file = run_dir / "run.log", run_dir / ".follow_offset"
offset = int(offset_file.read_text()) if offset_file.is_file() else 0
end = time.time() + minutes * 60
beat = time.time()
while True:
    if time.time() - beat > 60:  # keeps the terminal tool from parking a quiet wait in the background
        beat = time.time()
        print(f"... {time.strftime('%H:%M:%S')} waiting", flush=True)
    hit = False
    if log.is_file():
        with log.open("rb") as fh:
            fh.seek(offset)
            chunk = fh.read()
        if chunk:
            complete = chunk[: chunk.rfind(b"\n") + 1]
            offset += len(complete)
            offset_file.write_text(str(offset))
            for line in complete.decode("utf-8", "replace").splitlines():
                print(line[:400], flush=True)
                hit = hit or any(m in line.lower() for m in markers)
    try:
        done = json.loads((run_dir / "state.json").read_text(encoding="utf-8")).get("status") == "DONE"
    except (OSError, ValueError):
        done = False
    if hit or done or time.time() > end:
        print(f"FOLLOW_END hit={hit} done={done} at {time.strftime('%H:%M:%S')}")
        break
    time.sleep(5)
