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
        for _ in range(80):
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

    def test_stays_stopped_after_losing_the_line_for_long(self):
        # pink track: a line found again later was often another lane or an edge line
        self.ctrl.update(LaneResult([], [], False, 99), 848, 478)
        for _ in range(20):
            _, speed = self.ctrl.update(LaneResult(LINE, [], True, 0), 848, 478)
        self.assertEqual(speed, 0)
        self.assertTrue(self.ctrl.gave_up)

    def test_drives_on_after_a_short_gap(self):
        self.ctrl.update(LaneResult(LINE, [], True, 3), 848, 478)
        for _ in range(80):
            _, speed = self.ctrl.update(LaneResult(LINE, [], True, 0), 848, 478)
        self.assertEqual(speed, CFG["speed_max"])

    def test_wheel_eases_to_straight_while_the_line_is_missing(self):
        self.ctrl.wheel = 95.0
        wheels = [self.ctrl.update(LaneResult(LINE, [], True, age), 848, 478)[0] for age in (1, 2, 3, 4)]
        self.assertEqual(wheels, sorted(wheels, reverse=True))
        self.assertLess(wheels[-1], 75)

    def test_one_frame_jump_to_another_line_is_ignored(self):
        far_left = [(424, 450), (60, 380), (20, 300)]
        wheel = self.ctrl.update(LaneResult(far_left, [], True, 0), 848, 478)[0]
        self.assertEqual(wheel, self.wheel)                     # held, not full left
        for _ in range(CFG["jump_frames"]):
            wheel = self.ctrl.update(LaneResult(far_left, [], True, 0), 848, 478)[0]
        self.assertLess(wheel, self.wheel)                      # it stayed there: accepted

    def test_detector_and_controller_on_a_track_that_disappears(self):
        det, ctrl, frame = LaneDetector(), Controller(), sim_frame()
        for _ in range(20):
            lane = det.detect(frame)
            _, driving = ctrl.update(lane, 848, 478)
        self.assertEqual(lane.age, 0)
        self.assertGreater(driving, 0)                    # it drives (top speed is in config.json)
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


class UTurnTest(unittest.TestCase):
    """26 Dec: the car stopped in the middle of U-turns."""

    def lost_after(self, wheel, frames):
        ctrl = Controller()
        ctrl.wheel, ctrl.turns = wheel, [wheel] * 10
        return ctrl, [ctrl.update(LaneResult([], [], False, 20), 848, 478) for _ in range(frames)]

    def test_finishes_the_turn_when_the_line_leaves_the_picture_then_stops(self):
        limit = round(CFG["hold_turn_s"] * CFG["fps"])
        ctrl, sent = self.lost_after(85.0, limit + 30)
        self.assertTrue(all(w == 85 for w, _ in sent[:limit]))
        self.assertTrue(any(v > 0 for _, v in sent[:limit]))
        self.assertTrue(all(v <= CFG["speed_min"] for _, v in sent))
        self.assertTrue(all(v == 0 for _, v in sent[limit:]))      # never drives on blind for longer
        self.assertTrue(ctrl.gave_up)

    def test_no_blind_driving_on_a_straight(self):
        self.assertTrue(all(v == 0 for _, v in self.lost_after(55.0, 10)[1]))

    def test_follows_the_line_again_after_the_turn(self):
        ctrl, _ = self.lost_after(85.0, 10)
        for _ in range(20):
            ctrl.update(LaneResult(LINE, [], True, 0), 848, 478)
        self.assertFalse(ctrl.gave_up)
        self.assertGreater(ctrl.speed, 0)

    ACROSS = [(100, 440), (400, 350), (700, 330)]       # the dashes run to the right in front of the car
    MORE_ACROSS = [(100, 455), (400, 415), (700, 395)]

    def test_full_lock_in_a_u_turn_when_the_line_runs_across(self):
        ctrl = Controller()
        ctrl.u_left = 100                                # a U-turn was seen ahead
        for _ in range(CFG["u_wait_frames"]):            # a short wait first: farther from the inner tip
            self.assertLess(ctrl.u_turn(LaneResult(self.MORE_ACROSS, [], True, 0), 848, 478, 0.1, 0.0), 1.0)
        self.assertEqual(ctrl.u_turn(LaneResult(self.MORE_ACROSS, [], True, 0), 848, 478, 0.1, 0.0), 1.0)
        # Once the turn has begun it goes on, also when the line lies less across:
        self.assertEqual(ctrl.u_turn(LaneResult(self.ACROSS, [], True, 0), 848, 478, 0.1, 0.0), 1.0)

    def test_the_u_turn_does_not_begin_too_early(self):
        ctrl = Controller()                              # race 115027: full lock at 32 degrees, over the inner line
        ctrl.u_left = 100
        self.assertLess(ctrl.u_turn(LaneResult(self.ACROSS, [], True, 0), 848, 478, 0.1, 0.0), 1.0)
        # and the normal steering may not do it instead (race 120807):
        self.assertLessEqual(ctrl.u_turn(LaneResult(self.ACROSS, [], True, 0), 848, 478, 1.0, 0.0), CFG["u_wait_max"])

    def test_the_wait_ends_even_if_the_dashes_look_different_for_a_moment(self):
        ctrl = Controller()                              # simulator, 27 Dec: full lock never came, car left the lane
        ctrl.u_left = 100
        ctrl.u_turn(LaneResult(self.MORE_ACROSS, [], True, 0), 848, 478, 0.1, 0.0)
        for _ in range(CFG["u_wait_frames"]):
            ctrl.u_turn(LaneResult(LINE, [], True, 0), 848, 478, 0.1, 0.0)
        self.assertEqual(ctrl.u_turn(LaneResult(self.ACROSS, [], True, 0), 848, 478, 0.1, 0.0), 1.0)

    def test_the_u_turn_rules_end_when_the_dashes_run_straight_again(self):
        ctrl = Controller()                              # race 135404: still on in the last corner, full lock there
        ctrl.u_left, ctrl.u_in, ctrl.u_done, ctrl.u_across = 300, True, True, 50
        for _ in range(round(CFG["fps"])):
            self.assertTrue(ctrl.u_in)
            ctrl.u_turn(LaneResult(LINE, [], True, 0), 848, 478, 0.1, 0.0)
        self.assertFalse(ctrl.u_in or ctrl.u_left)
        for _ in range(10):                              # the sharp last corner comes soon after: not a new U-turn
            ctrl.u_turn(LaneResult(LINE, [], True, 0), 848, 478, 0.1, 90.0)
        self.assertEqual(ctrl.u_left, 0)
        ctrl.u_rest = 0                                  # u_max_s later the next U-turn may begin
        ctrl.u_turn(LaneResult(LINE, [], True, 0), 848, 478, 0.1, 90.0)
        self.assertGreater(ctrl.u_left, 0)
        self.assertEqual(ctrl.u_turn(LaneResult(self.ACROSS, [], True, 0), 848, 478, 0.1, 0.0), 0.1)

    def test_the_waiting_wheel_still_counts_as_a_turn_when_the_line_is_lost(self):
        self.assertGreaterEqual(50 * CFG["u_wait_max"], CFG["hold_turn_min"])   # else the car stops there for good

    def test_later_u_turns_wait_longer_than_the_first(self):
        for done, frames in ((False, CFG["u_wait_frames"]), (True, CFG["u_wait_frames_next"])):     # race 132658
            ctrl = Controller()
            ctrl.u_left, ctrl.u_done = 100, done
            out = [ctrl.u_turn(LaneResult(self.MORE_ACROSS, [], True, 0), 848, 478, 0.1, 0.0) for _ in range(frames + 1)]
            self.assertLess(max(out[:-1]), 1.0)
            self.assertEqual(out[-1], 1.0)

    def test_a_u_turn_is_recognised_at_85_degrees_but_a_short_peak_is_not(self):
        for frames, seen in ((4, False), (6, True)):         # races 115027 and 122514 showed only 80-100 degrees
            ctrl = Controller()
            for _ in range(frames):
                ctrl.u_turn(LaneResult(self.ACROSS, [], True, 0), 848, 478, 0.1, 85.0)
            self.assertEqual(ctrl.u_left > 0, seen)

    def test_a_line_read_from_the_wrong_end_does_not_turn_the_wheel_back(self):
        ctrl = Controller()                              # race 182233: 100 -> 19% in the middle of the U-turn
        ctrl.u_left, ctrl.wheel, ctrl.turns = 100, 100.0, [100.0] * 10
        wrong_end = [(700, 440), (400, 430), (100, 425)]
        for _ in range(6):
            wheel = ctrl.update(LaneResult(list(wrong_end), [], True, 0), 848, 478)[0]
        self.assertGreater(wheel, 80)

    def test_a_normal_bend_keeps_its_steering(self):
        ctrl = Controller()
        for _ in range(20):                              # the first bend of the pink track: at most ~75 degrees
            self.assertEqual(ctrl.u_turn(LaneResult(self.ACROSS, [], True, 0), 848, 478, 0.1, 75.0), 0.1)

    def test_sees_long_dashes_when_the_car_stands_across_the_road(self):
        img = np.full((478, 848, 3), (190, 100, 220), np.uint8)    # pink mat, dashes as in race 093355
        for a, b in (((150, 440), (360, 412)), ((466, 415), (685, 402)), ((780, 394), (847, 386))):
            cv2.line(img, a, b, (40, 20, 40), 9)
        keep = CFG["wide_dash"]
        try:
            CFG["wide_dash"] = 0
            self.assertFalse(LaneDetector("white").detect(img).ok)
            CFG["wide_dash"] = keep
            self.assertEqual(len(LaneDetector("white").detect(img).center_pts), 3)
        finally:
            CFG["wide_dash"] = keep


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


class PredictTest(unittest.TestCase):
    """Predictive steering: steer for where the car will be when the command acts."""

    def line(self, bend):
        # a middle line straight ahead that bends to one side further away (image pixels)
        return [(424 + bend * i * i, 470 - 30 * i) for i in range(8)]

    def test_turns_towards_a_bend(self):
        from lane import predict_steer
        self.assertGreater(predict_steer(self.line(+3), 848, 478, []), 0.05)
        self.assertLess(predict_steer(self.line(-3), 848, 478, []), -0.05)

    def test_already_turning_means_less_steering(self):
        from lane import predict_steer
        idle = predict_steer(self.line(+3), 848, 478, [(50, 30)] * 14)
        turning = predict_steer(self.line(+3), 848, 478, [(90, 30)] * 14)
        self.assertLess(turning, idle)


class TurnAheadTest(unittest.TestCase):
    """After a hard left turn, the commands still in the air will turn the car further left:
    the controller must already steer less left (or right) than the picture alone says."""

    def test_coming_turn_reduces_steering(self):
        from lane import CFG, Controller
        keep = dict(CFG)
        try:
            CFG.update(yaw_frames=14, yaw_gain=0.5, predict_frames=0)
            c = Controller()
            self.assertEqual(c.coming_yaw(), 0.0)
            c.sent = [(0, 30)] * 14                     # 14 frames of full left
            self.assertLess(c.coming_yaw(), -5)        # it will still turn left by some degrees
            pts = [(640, 700), (600, 500), (560, 400)]  # line a little to the left
            _, plain = __import__("lane").aim(pts, 1280, 720)
            _, ahead = __import__("lane").aim(pts, 1280, 720, c.coming_yaw())
            self.assertLess(plain, 0)
            self.assertGreater(ahead, plain)            # less left
        finally:
            CFG.clear()
            CFG.update(keep)


class BendSpeedTest(unittest.TestCase):
    """Slow before a bend that is seen ahead, speed up only little by little after it."""

    def test_slow_for_bend_and_gentle_speed_up(self):
        from lane import CFG, Controller, LaneResult
        keep = dict(CFG)
        try:
            CFG.update(speed_max=50, speed_min=15, bend_slow_deg=35, accel_pct_s=20, predict_frames=0, yaw_frames=0)
            straight = [(640, 710), (640, 560), (640, 480), (640, 440), (640, 420)]
            bend = [(640, 710), (650, 560), (700, 480), (800, 440), (950, 420)]
            c = Controller()
            speeds = [c.update(LaneResult(center_pts=straight, edge_pts=[], ok=True), 1280, 720)[1] for _ in range(50)]
            self.assertLessEqual(speeds[0], 16)                    # starts slowly
            self.assertLess(speeds[10], speeds[30])                # speeds up little by little
            self.assertEqual(speeds[-1], 50)
            slow = c.update(LaneResult(center_pts=bend, edge_pts=[], ok=True), 1280, 720)[1]
            self.assertLess(slow, 30)                              # at once slower for the bend
        finally:
            CFG.clear()
            CFG.update(keep)


class StayOnLineTest(unittest.TestCase):
    """With the same far target, a car that is beside the dashes steers back toward them."""

    def test_steers_toward_the_nearest_dash(self):
        from lane import CFG, Controller, LaneResult
        keep = dict(CFG)
        try:
            CFG.update(predict_frames=0, yaw_frames=0, accel_pct_s=0, crawl_duty=1.0)
            on = [(640, 715), (640, 560), (640, 480), (640, 440)]
            beside = [(760, 715), (700, 560), (660, 480), (640, 440)]     # dashes start right of the car
            CFG["center_gain"] = 0.0
            plain = Controller().update(LaneResult(beside, [], True), 1280, 720)[0]
            CFG["center_gain"] = 0.3
            fixed = Controller().update(LaneResult(beside, [], True), 1280, 720)[0]
            self.assertGreater(fixed, plain)                              # more to the right
            self.assertEqual(Controller().update(LaneResult(on, [], True), 1280, 720)[0], 50)
        finally:
            CFG.clear()
            CFG.update(keep)
