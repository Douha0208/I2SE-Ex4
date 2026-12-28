"""The benchmark is fair: repeatable, leaves the settings alone, and sees a bad controller."""
import unittest

import helpers  # noqa: F401
from config import load
from benchmark import TEST, TRAIN, run_one, score
from lane import CFG
from simulator import SIM
from train import clearly_better


class BenchmarkTest(unittest.TestCase):
    def test_repeatable_and_leaves_no_traces(self):
        before = dict(CFG), dict(SIM)
        job = (TRAIN["s_loop +80 ms delay"], {"gain": 0.9}, 40, 2)
        self.assertEqual(run_one(job), run_one(job))
        self.assertEqual((dict(CFG), dict(SIM)), before)

    def test_bad_controller_is_not_safe(self):
        # about the benchmark, not our car: a small delay, so the result does not depend on config.json
        track, rev, change, start = TRAIN["s_loop"]
        task = (track, rev, {**change, "delay_frames": 2 - load()["simulator"]["delay_frames"]}, start)
        good, bad = (run_one((task, s, 40, 12)) for s in ({"gain": 0.6, "predict_frames": 0}, {"gain": 0.1, "full_lock_deg": 0, "predict_frames": 0, "center_gain": 0, "crawl_duty": 1.0, "bend_slow_deg": 0, "yaw_frames": 0}))
        self.assertTrue(good["safe"])
        self.assertFalse(bad["safe"])
        self.assertGreater(score([good]), score([bad]))

    def test_safe_and_free_room_come_before_distance(self):
        def r(meters, used, safe=True):
            return {"meters": meters, "used": used, "safe": safe}
        self.assertGreater(score([r(5, .5), r(5, .5)]), score([r(50, .1), r(50, 1.1, False)]))
        self.assertGreater(score([r(10, .4)]), score([r(11, .8)]))

    def test_training_ignores_tiny_differences(self):
        self.assertFalse(clearly_better((12, 7.0), (12, 6.9)))
        self.assertFalse(clearly_better((11, 9.0), (12, 6.9)))
        self.assertTrue(clearly_better((12, 7.5), (12, 6.9)))
        self.assertTrue(clearly_better((12, 5.0), (11, 6.9)))

    def test_training_never_sees_the_test_track(self):
        self.assertNotIn("test_loop", [s[0] for s in TRAIN.values()])
        self.assertFalse(set(TRAIN) & set(TEST))


if __name__ == "__main__":
    unittest.main()


class CarModelTest(unittest.TestCase):
    """The simulated car turns like the real one: full left and full right drive the measured circles."""

    def test_turning_circles_match_the_measurement(self):
        import math
        import simulator
        for wheel, key in ((0, "turn_r_left_cm"), (100, "turn_r_right_cm")):
            car = simulator.Car(0.0, 0.0, 0.0)
            pts = []
            for _ in range(4000):
                car.step(wheel, 30, 0.01)
                pts.append((car.x, car.y))
            xs, ys = [p[0] for p in pts[2000:]], [p[1] for p in pts[2000:]]
            radius = (max(xs) - min(xs) + max(ys) - min(ys)) / 4
            self.assertAlmostEqual(radius, simulator.SIM[key], delta=0.5)
