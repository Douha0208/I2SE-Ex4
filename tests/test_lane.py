import unittest

import cv2
import numpy as np

import helpers  # noqa: F401
from lane import CFG, Controller, LaneDetector, LaneResult, draw_overlay
from simulator import SIM, Camera, Track

LINE = [(424, 450), (424, 350), (424, 260)]


def sim_frame(index=0):
    np.random.seed(1)
    track = Track("s_loop")
    x, y = track.center[index]
    tx, ty = track.tangent[index]
    return Camera().render(track.texture, x, y, float(np.arctan2(ty, tx)))


class LostLineTest(unittest.TestCase):
    def setUp(self):
        self.ctrl = Controller()
        for _ in range(20):
            self.wheel, self.speed = self.ctrl.update(LaneResult(LINE, [], True, 0), 848, 478)

    def test_brakes_from_the_first_frame_without_the_line(self):
        self.assertEqual(self.speed, CFG["speed_max"])
        speeds = [self.ctrl.update(LaneResult(LINE, [], True, age), 848, 478)[1] for age in (1, 2, 3)]
        self.assertLess(speeds[0], self.speed)
        self.assertEqual(speeds, sorted(speeds, reverse=True))
        self.assertIsNone(self.ctrl.target)

    def test_old_line_does_not_steer(self):
        old = LaneResult([(700, 450), (800, 350), (840, 260)], [], True, 3)
        self.assertEqual(self.ctrl.update(old, 848, 478)[0], self.wheel)

    def test_full_stop_when_lost_for_long(self):
        self.assertEqual(self.ctrl.update(LaneResult([], [], False, CFG["lost_frames"] + 1), 848, 478)[1], 0)

    def test_drives_on_when_the_line_is_back(self):
        self.ctrl.update(LaneResult([], [], False, 99), 848, 478)
        for _ in range(20):
            _, speed = self.ctrl.update(LaneResult(LINE, [], True, 0), 848, 478)
        self.assertEqual(speed, CFG["speed_max"])

    def test_detector_and_controller_on_a_track_that_disappears(self):
        det, ctrl, frame = LaneDetector(), Controller(), sim_frame()
        for _ in range(20):
            lane = det.detect(frame)
            _, driving = ctrl.update(lane, 848, 478)
        self.assertEqual(lane.age, 0)
        self.assertGreater(driving, 30)
        blank = np.full_like(frame, 200)
        speeds = []
        for i in range(CFG["lost_frames"] + 1):
            lane = det.detect(blank)
            self.assertEqual(lane.age, i + 1)
            speeds.append(ctrl.update(lane, 848, 478)[1])
        self.assertLess(speeds[0], driving)
        self.assertEqual(speeds[-1], 0)

    def test_never_saw_a_line(self):
        det, ctrl = LaneDetector(), Controller()
        blank = np.full((478, 848, 3), 200, np.uint8)
        self.assertEqual(ctrl.update(det.detect(blank), 848, 478), (50, 0))


class BigImageTest(unittest.TestCase):
    def test_same_answer_for_any_camera_resolution(self):
        for index in (30, 300, 500):
            frame = sim_frame(index)
            wheel_small = Controller().update(LaneDetector().detect(frame), 848, 478)[0]
            for w, h in ((1280, 720), (1920, 1080)):
                big = cv2.resize(frame, (w, h), interpolation=cv2.INTER_CUBIC)
                lane = LaneDetector().detect(big)
                self.assertTrue(lane.ok)
                # Not exactly equal: two far dashes can just (not) be merged into one after resizing.
                self.assertAlmostEqual(Controller().update(lane, w, h)[0], wheel_small, delta=6)
                self.assertEqual(draw_overlay(big, lane, 50, 0).shape, big.shape)


class SimulatorTest(unittest.TestCase):
    def test_video_size(self):
        self.assertEqual(sim_frame().shape, (SIM["height"], SIM["width"], 3))


if __name__ == "__main__":
    unittest.main()
