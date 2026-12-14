"""Runs `bench2_fallback.py stop` when the run has not reached DONE by its deadline. Usage: py -3.13 watchdog.py <run dir> <minutes>"""
import json
import subprocess
import sys
import time
from pathlib import Path

run_dir, minutes = Path(sys.argv[1]), float(sys.argv[2])
deadline = time.time() + minutes * 60


def note(message: str) -> None:
    with (run_dir / "watchdog.log").open("a", encoding="utf-8") as out:
        out.write(time.strftime("%Y-%m-%dT%H:%M:%S") + " " + message + "\n")


note(f"started; deadline {time.strftime('%H:%M:%S', time.localtime(deadline))}")
while time.time() < deadline:
    try:
        if json.loads((run_dir / "state.json").read_text(encoding="utf-8")).get("status") == "DONE":
            note("run is DONE; no action")
            sys.exit(0)
    except (OSError, ValueError):
        pass
    time.sleep(30)
note("deadline reached; running bench2_fallback.py stop")
r = subprocess.run([sys.executable, str(Path(__file__).with_name("bench2_fallback.py")), "stop", str(run_dir)],
                   capture_output=True, text=True, encoding="utf-8", errors="replace")
note(f"stop exit {r.returncode}: {r.stdout[-1500:]} {r.stderr[-600:]}")
