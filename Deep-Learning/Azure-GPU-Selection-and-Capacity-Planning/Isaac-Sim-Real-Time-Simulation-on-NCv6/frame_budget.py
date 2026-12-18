"""Frame-time arithmetic for an Isaac Sim real-time test, without Isaac Sim.

Mean FPS and the real-time factor follow NVIDIA's benchmark recorder
(isaacsim.benchmark.services, datarecorders/app_frametime.py, Isaac Sim v6.0.0):
  Mean FPS         = 1000 / mean frame time in ms
  Real Time Factor = simulated time / elapsed wall-clock time

  python frame_budget.py --frame-ms 40               one frame time (the running example)
  python frame_budget.py --fps 30                    one frame rate
  python frame_budget.py --samples frametimes.json   a JSON list of per-frame times in ms from your own run
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PHYSICS_DT_S = 1 / 60  # physics_dt of NVIDIA's Nova Carter benchmark, and the PhysicsScene default
GUI_STEP_S = 1 / 60    # full GUI default: each frame advances the timeline by 1 / timeCodesPerSecond (60)
STEP_30_S = 1 / 30     # a timeline step that keeps pace with the wall clock at exactly 30 FPS


def budget_ms(target_fps: float) -> float:
    return 1000.0 / target_fps


def physics_steps_to_keep_up(frame_ms: float, physics_dt_s: float = PHYSICS_DT_S) -> float:
    return frame_ms / (physics_dt_s * 1000.0)


def rtf_fixed_step(fps: float, step_s: float) -> float:
    """Simulated seconds per wall-clock second when every frame advances the timeline by a fixed step."""
    return fps * step_s


def mean_fps(samples_ms: list[float]) -> float:
    return round(1000.0 / (sum(samples_ms) / len(samples_ms)), 3)


def per_second_fps(samples_ms: list[float]) -> list[int]:
    """Frames that finished in each whole wall-clock second; a last partial second is left out."""
    counts, elapsed, second, n = [], 0.0, 1, 0
    for ms in samples_ms:
        elapsed += ms
        while elapsed > second * 1000.0 + 1e-6:
            counts.append(n)
            n, second = 0, second + 1
        n += 1
    if abs(elapsed - second * 1000.0) <= 1e-6:
        counts.append(n)
    return counts


def report_rate(fps: float, target: float, robots: int, cameras: int, width: int, height: int) -> list[str]:
    frame_ms = 1000.0 / fps
    over = frame_ms - budget_ms(target)
    images = robots * cameras
    pixels = images * width * height
    return [
        f'Target {target:g} FPS: {budget_ms(target):.1f} ms per frame',
        f'Frame {frame_ms:.1f} ms: {fps:.1f} FPS, ' + (f'{over:.1f} ms over the budget' if over > 0.05 else 'within the budget'),
        f'Physics step 1/60 s = {PHYSICS_DT_S * 1000:.1f} ms: {physics_steps_to_keep_up(frame_ms):.1f} steps per frame to keep up with the wall clock',
        f'Real-time factor if each frame advances a fixed 1/60 s (full GUI default): {rtf_fixed_step(fps, GUI_STEP_S):.2f}',
        f'Real-time factor if each frame advances a fixed 1/30 s: {rtf_fixed_step(fps, STEP_30_S):.2f}',
        f'Sensor load, {robots} robots x {cameras} camera images at {width}x{height}: {images} images and {pixels:,} pixels per frame; '
        f'{images * target:,.0f} images and {pixels * target:,.0f} pixels per second at {target:g} FPS',
    ]


def report_samples(samples_ms: list[float], target: float) -> list[str]:
    seconds = per_second_fps(samples_ms)
    slow = [ms for ms in samples_ms if ms > budget_ms(target)]
    below = [n for n in seconds if n < target]
    lines = [
        f'Frames {len(samples_ms)}, wall time {sum(samples_ms) / 1000:.2f} s, Mean FPS {mean_fps(samples_ms):.3f}',
        f'Frames over the {budget_ms(target):.1f} ms budget: {len(slow)} of {len(samples_ms)}; slowest frame {max(samples_ms):.1f} ms',
    ]
    if seconds:
        lines.append(f'Whole seconds below {target:g} FPS: {len(below)} of {len(seconds)}; lowest second {min(seconds)} frames')
    else:
        lines.append('Whole seconds: none (the samples cover less than one second)')
    return lines


def load_samples(path: Path) -> list[float]:
    data = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data, list) or not data or not all(isinstance(x, (int, float)) and x > 0 for x in data):
        raise SystemExit(f'frame_budget: {path} must hold a JSON list of positive frame times in ms')
    return [float(x) for x in data]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument('--frame-ms', type=float, help='one frame time in milliseconds')
    src.add_argument('--fps', type=float, help='one frame rate in frames per second')
    src.add_argument('--samples', type=Path, help='JSON list of per-frame times in ms (App_Update Frametime Samples)')
    p.add_argument('--target-fps', type=float, default=30.0)
    p.add_argument('--robots', type=int, default=3)
    p.add_argument('--cameras', type=int, default=8, help='camera images per robot; 8 = 4 Hawk stereo pairs')
    p.add_argument('--width', type=int, default=1920)
    p.add_argument('--height', type=int, default=1200)
    a = p.parse_args(argv)
    if a.samples is not None:
        lines = report_samples(load_samples(a.samples), a.target_fps)
    else:
        if (a.fps if a.fps is not None else a.frame_ms) <= 0:
            raise SystemExit('frame_budget: the frame time or frame rate must be positive')
        fps = a.fps if a.fps is not None else 1000.0 / a.frame_ms
        lines = report_rate(fps, a.target_fps, a.robots, a.cameras, a.width, a.height)
    print('\n'.join(lines))
    return 0


if __name__ == '__main__':
    sys.exit(main())
