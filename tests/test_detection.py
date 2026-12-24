"""The right line on synthetic floors of both styles, with the distractions we met in the videos."""
import json
import math
import unittest
from unittest import mock

import cv2
import numpy as np

import helpers  # noqa: F401
from config import load
from evaluate_lane import LABELS, judge
from lane import CFG, LaneDetector, LaneResult

W, H = 848, 478
STEP = 0.75                                     # camera heights between dashes, as in the videos


def real_camera(test):
    """The simulator changes the camera numbers; use the ones of the real camera in this test."""
    patch = mock.patch.dict(CFG, load()["controller"])
    patch.start()
    test.addCleanup(patch.stop)


def px(x, z):
    """Floor position (camera heights) -> pixel."""
    d = 0.47 * W / z
    return W / 2 + x * d, 0.45 * H + d


def floor_image(style="white", bend=0.0, skip=(), neighbor=False):
    """A road seen from the car. Returns (image, true centers of the dashes)."""
    mat, paint = ((205, 210, 205), (25, 25, 25)) if style == "white" else ((60, 55, 55), (215, 215, 215))
    img = np.full((H, W, 3), (120, 130, 140), np.uint8)
    cv2.fillPoly(img, [np.int32([px(-9, 9), px(9, 9), (W, H), (0, H)])], mat)

    def strip(x0, z0, x1, z1, half):
        n = np.array([z1 - z0, x0 - x1]) / math.hypot(x1 - x0, z1 - z0) * half
        pts = [px(x0 + n[0], z0 + n[1]), px(x1 + n[0], z1 + n[1]), px(x1 - n[0], z1 - n[1]), px(x0 - n[0], z0 - n[1])]
        cv2.fillPoly(img, [np.int32(pts)], paint, cv2.LINE_AA)

    def center(z):
        return bend * (z - 1.5) ** 2

    truth = []
    for k in range(6):
        z = 2.0 + k * STEP
        if k not in skip:
            strip(center(z - .17), z - .17, center(z + .17), z + .17, 0.06)
        truth.append(px(center(z), z))
        if neighbor:
            strip(center(z - .17) - 3.2, z - .17, center(z + .17) - 3.2, z + .17, 0.06)
    for side in (-1.5, 1.5):
        for z in np.arange(1.0, 7.0, 0.25):
            strip(center(z) + side, z, center(z + .26) + side, z + .26, 0.05)
    return img, truth


class RightLineTest(unittest.TestCase):
    def setUp(self):
        real_camera(self)

    def assert_right(self, img, truth, style):
        lane = LaneDetector(style).detect(img)
        self.assertEqual(judge(lane, truth), "correct", (style, lane.center_pts, truth))

    def test_straight_and_bends(self):
        for style in ("white", "dark"):
            for bend in (-0.12, 0.0, 0.12):
                self.assert_right(*floor_image(style, bend), style)

    def test_one_missing_dash(self):
        for style in ("white", "dark"):
            for k in (1, 2):
                self.assert_right(*floor_image(style, 0.05, skip=(k,)), style)

    def test_blur_and_light(self):
        for style in ("white", "dark"):
            img, truth = floor_image(style, 0.08)
            side = (img * np.linspace(.45, 1, W)[None, :, None]).astype(np.uint8)
            for changed in (cv2.blur(img, (15, 1)), cv2.convertScaleAbs(img, alpha=.6),
                            cv2.convertScaleAbs(img, alpha=1.2), side):
                self.assert_right(changed, truth, style)

    def test_shoe_and_neighbor_road(self):
        for style in ("white", "dark"):
            img, truth = floor_image(style, neighbor=True)
            color = (20, 20, 20) if style == "white" else (230, 230, 230)
            cv2.ellipse(img, (650, 330), (90, 40), 0, 0, 360, color, -1)
            self.assert_right(img, truth, style)

    def test_colored_marks_on_the_dark_mat_are_not_dashes(self):
        img, _ = floor_image("dark", skip=range(6))
        for k in range(6):
            x, y = px(0, 2.0 + k * STEP)
            cv2.ellipse(img, (int(x), int(y)), (int(.1 * (y - 215)), int(.05 * (y - 215)) + 1), 0, 0, 360, (0, 200, 220), -1)
        self.assertGreater(LaneDetector("dark").detect(img).age, 0)

    def test_no_dashes_means_not_seen(self):
        for style in ("white", "dark"):
            self.assertGreater(LaneDetector(style).detect(floor_image(style, skip=range(6))[0]).age, 0)
            noise = np.random.default_rng(1).normal(120, 12, (H, W, 3)).clip(0, 255).astype(np.uint8)
            self.assertGreater(LaneDetector(style).detect(noise).age, 0)


class EvaluatorTest(unittest.TestCase):
    TRUTH = [(424, 450), (424, 350), (424, 260)]

    def setUp(self):
        real_camera(self)

    def test_verdicts(self):
        off = [(x + 60, y) for x, y in self.TRUTH]
        for pts, age, truth, verdict in ((self.TRUTH, 0, self.TRUTH, "correct"), (off, 0, self.TRUTH, "WRONG"),
                                         (self.TRUTH, 2, self.TRUTH, "missed"), (self.TRUTH, 0, [], "WRONG"),
                                         ([], 5, [], "correct")):
            self.assertEqual(judge(LaneResult(pts, [], bool(pts), age), truth), verdict)

    def test_tuning_and_validation_are_different_videos(self):
        videos = json.loads(LABELS.read_text(encoding="utf-8"))["videos"].values()
        for style in ("white", "dark"):
            self.assertEqual({v["split"] for v in videos if v["track"] == style}, {"tuning", "validation"})


if __name__ == "__main__":
    unittest.main()
