"""Offline tests for frame_budget.py: the running example's numbers and the per-second count of a run's samples.

    python -m unittest discover -s tests -v
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import frame_budget as fb  # noqa: E402


def run(*args: str) -> str:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        fb.main(list(args))
    return out.getvalue()


class RunningExampleTests(unittest.TestCase):
    def test_a_40_ms_frame(self) -> None:
        text = run('--frame-ms', '40')
        for token in ('33.3 ms per frame', '25.0 FPS, 6.7 ms over the budget', '2.4 steps per frame',
                      '(full GUI default): 0.42', 'fixed 1/30 s: 0.83', '24 images and 55,296,000 pixels per frame',
                      '720 images and 1,658,880,000 pixels per second at 30 FPS'):
            self.assertIn(token, text)

    def test_30_fps_with_the_gui_default_step_is_half_speed(self) -> None:
        text = run('--fps', '30')
        self.assertIn('(full GUI default): 0.50', text)
        self.assertIn('fixed 1/30 s: 1.00', text)
        self.assertIn('within the budget', text)

    def test_nvidia_server_and_workstation_gap(self) -> None:
        self.assertEqual(round((1 - 37.30 / 48.08) * 100), 22)


class SampleTests(unittest.TestCase):
    def test_mean_fps_uses_the_recorder_formula(self) -> None:
        self.assertEqual(fb.mean_fps([30.0, 40.0, 50.0]), 25.0)

    def test_whole_seconds(self) -> None:
        self.assertEqual(fb.per_second_fps([40.0] * 50), [25, 25])
        self.assertEqual(fb.per_second_fps([25.0] * 80), [40, 40])

    def test_a_stall_shows_as_a_second_with_no_frame(self) -> None:
        self.assertEqual(fb.per_second_fps([10.0] * 90 + [1500.0] + [10.0] * 50), [90, 0])

    def test_samples_file(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'frametimes.json'
            path.write_text(json.dumps([40.0] * 50), encoding='utf-8')
            text = run('--samples', str(path))
        self.assertIn('Frames 50, wall time 2.00 s, Mean FPS 25.000', text)
        self.assertIn('Frames over the 33.3 ms budget: 50 of 50', text)
        self.assertIn('Whole seconds below 30 FPS: 2 of 2; lowest second 25 frames', text)

    def test_bad_samples_file_stops(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'frametimes.json'
            path.write_text(json.dumps({'Mean FPS': 25}), encoding='utf-8')
            with self.assertRaises(SystemExit):
                run('--samples', str(path))


if __name__ == '__main__':
    unittest.main()
