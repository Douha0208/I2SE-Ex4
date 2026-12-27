"""The general controller (config_general.json). The pink-track controller has its own tests in test_lane.py."""
import json
import math
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import config  # noqa: E402
from lane import CFG, Controller, LaneResult  # noqa: E402
from path_controller import PathController, make_controller  # noqa: E402

GENERAL = config.load(ROOT / "config_general.json")
W, H = 848, 478


def seen(floor_cm) -> LaneResult:
    """Dashes at these places on the floor (X right, Z ahead, cm) -> what the detector reports."""
    pts = []
    for x, z in floor_cm:
        z_steps = z / CFG["step_cm"]
        below = CFG["focal"] * W / (z_steps * CFG["dash_step"])
        pts.append((round(W / 2 + x / z * CFG["focal"] * W), round(CFG["horizon"] * H + below)))
    return LaneResult(pts, [], True)


def arc(radius: float, n: int = 7) -> LaneResult:
    return seen([(radius * (1 - math.cos(s / abs(radius))) if radius > 0 else radius * (1 - math.cos(s / radius)),
                  abs(radius) * math.sin(s / abs(radius))) for s in (6 + 5.8 * i for i in range(n))])


class PathControllerTest(unittest.TestCase):
    def setUp(self):
        p = patch.dict(CFG, GENERAL["controller"])
        p.start()
        self.addCleanup(p.stop)

    def drive(self, lane, n=40):
        c = make_controller(50)
        for _ in range(n):
            out = c.update(lane, W, H)
        return out

    def test_only_the_general_settings_choose_it(self):
        self.assertIsInstance(make_controller(), PathController)
        with patch.dict(CFG, config.load(ROOT / "config.json")["controller"], clear=False):
            CFG.pop("path_mode")
            self.assertIsInstance(make_controller(), Controller)

    def test_safety_and_car_settings_are_the_same_as_in_the_frozen_version(self):
        frozen = config.load(ROOT / "config.json")
        self.assertEqual(GENERAL["safety"], frozen["safety"])
        self.assertEqual(GENERAL["car"], frozen["car"])
        self.assertEqual({k: GENERAL["controller"][k] for k in ("lost_frames", "mat_min_sat")},
                         {k: frozen["controller"][k] for k in ("lost_frames", "mat_min_sat")})

    def test_straight_is_fast_and_straight(self):
        wheel, speed = self.drive(seen([(0, 6 + 5.8 * i) for i in range(8)]))
        self.assertAlmostEqual(wheel, 50, delta=4)
        self.assertGreater(speed, 40)

    def test_tighter_bend_means_more_wheel_and_less_speed(self):
        wide, tight = self.drive(arc(40)), self.drive(arc(15))
        self.assertGreater(tight[0], wide[0])
        self.assertLess(tight[1], wide[1])
        self.assertLess(self.drive(arc(-25))[0], 40)                 # left bend -> left

    def test_speed_limit_is_kept(self):
        c = make_controller(30)
        for _ in range(60):
            _, speed = c.update(seen([(0, 6 + 5.8 * i) for i in range(8)]), W, H)
            self.assertLessEqual(speed, 30)

    def test_line_lost_on_a_straight_stops_for_good(self):
        c, straight = make_controller(50), seen([(0, 6 + 5.8 * i) for i in range(8)])
        for _ in range(30):
            c.update(straight, W, H)
        for i in range(CFG["lost_frames"] + 2):
            out = c.update(LaneResult(straight.center_pts, [], i < 10, i + 1), W, H)
        self.assertEqual(out[1], 0)
        self.assertEqual(c.update(straight, W, H)[1], 0)              # a person must start it again

    def test_line_lost_in_a_bend_stops_in_the_end(self):
        c, bend = make_controller(50), arc(12)
        for _ in range(30):
            c.update(bend, W, H)
        speeds = [c.update(LaneResult(bend.center_pts, [], i < 10, i + 1), W, H)[1] for i in range(140)]
        self.assertGreater(speeds[20], 0)                             # goes on turning ...
        self.assertEqual(speeds[-1], 0)                               # ... but not for ever

    def test_pencil_mark_before_the_line_is_cut_off(self):
        pts = PathController._no_kinks(np.array([(8.0, 6), (0, 7), (0, 13), (0, 19), (1, 25)]))
        self.assertEqual(len(pts), 4)
        self.assertEqual(tuple(pts[0]), (0, 7))


if __name__ == "__main__":
    unittest.main()
