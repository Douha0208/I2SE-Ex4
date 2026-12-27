"""Whole runs of drive_car against a fake car, with a simulated FPV video as the camera."""
import csv
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

from helpers import FakeCar
import drive_car
from check_recording import check
from lane import LaneDetector, LaneResult
from recorder import HEADER, Recorder
from test_lane import sim_frame

FPS = 25


def write_video(path, frames, fps=FPS):
    w = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, frames[0].shape[1::-1])
    for f in frames:
        w.write(f)
    w.release()


class DriveTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frames = [sim_frame(i) for i in range(0, 80)]

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)    # Windows: a frozen camera keeps its file open
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.car = FakeCar()
        self.addCleanup(self.car.close)
        self.video = self.dir / "cam.mp4"
        write_video(self.video, self.frames)

    def run_main(self, *extra):
        argv = ["drive_car.py", "--source", str(self.video), "--car-ip", "127.0.0.1", "--port",
                str(self.car.port), "--out-dir", str(self.dir / "out"), *extra]
        with mock.patch.object(sys, "argv", argv), mock.patch("builtins.print"):
            code = drive_car.main()
        run = next((self.dir / "out").iterdir())
        with open(run / "controls.csv", newline="") as f:
            return code, run, list(csv.DictReader(f))

    def test_normal_run_records_everything_and_stops(self):
        code, run, rows = self.run_main()
        problems, facts = check(run)
        self.assertEqual((code, problems), (0, []), facts)
        self.assertGreaterEqual(len(rows), 75)
        self.assertEqual(list(rows[0]), HEADER)
        self.assertTrue((run / "config.json").exists())
        self.assertGreater(max(p[2] for p in self.car.got), 0x80)
        self.assertLessEqual(max(float(r["speed"]) for r in rows), drive_car.CAR["speed_cap"])
        self.assertEqual([p[2] for p in self.car.got[-10:]], [0x80] * 10)

    def test_slow_controller_still_gives_a_complete_recording(self):   # regression: skipped frames were lost
        real = LaneDetector.detect

        def slow(self, frame):
            time.sleep(0.1)
            return real(self, frame)
        with mock.patch.object(LaneDetector, "detect", slow):
            code, run, rows = self.run_main()
        problems, facts = check(run)
        self.assertEqual((code, problems), (0, []), facts)
        self.assertGreater(facts["skipped_by_controller"], 30)

    def test_1080p_camera_is_recorded_completely(self):               # regression: writing was too slow
        write_video(self.video, [cv2.resize(f, (1920, 1080)) for f in self.frames])
        code, run, _ = self.run_main()
        problems, facts = check(run)
        self.assertEqual((code, problems), (0, []), facts)
        cap = cv2.VideoCapture(str(run / "original.mp4"))
        self.assertEqual(cap.read()[1].shape, (1080, 1920, 3))
        cap.release()

    def test_frozen_camera_is_a_final_stop(self):
        real = cv2.VideoCapture

        class Freezing:
            def __init__(self, src):
                self.cap, self.n = real(src), 0

            def read(self):
                self.n += 1
                if self.n > 40:
                    time.sleep(3)                    # the stream hangs, then comes back
                return self.cap.read()

            def __getattr__(self, name):
                return getattr(self.cap, name)
        with mock.patch.object(drive_car.cv2, "VideoCapture", Freezing):
            t0 = time.monotonic()
            code, run, rows = self.run_main("--seconds", "20")
        self.assertEqual(code, 2)
        self.assertLess(time.monotonic() - t0, 8)
        self.assertEqual(self.car.got[-1][2], 0x80)
        moving = [t for t, _, throttle in self.car.got if throttle > 0x80]
        self.assertLess(moving[-1] - moving[0], 40 / FPS + 0.5)

    def test_dry_run_sends_nothing(self):
        self.run_main("--dry-run", "--seconds", "1")
        self.assertEqual(self.car.got, [])


class RecorderTest(unittest.TestCase):
    def record(self, folder, times, fps):
        rec = Recorder(folder, fps)
        lane = LaneResult([], [], False, 5)
        for i, t in enumerate(times):
            rec.add(i, t, np.full((120, 160, 3), i % 255, np.uint8), lane, 50, 0, None, True)
            time.sleep(0.001)
        rec.close()
        return rec

    def test_row_n_is_frame_n(self):
        with tempfile.TemporaryDirectory() as d:
            self.record(Path(d), [i / 25 for i in range(200)], 25)
            self.assertEqual(check(Path(d))[0], [])
            cap = cv2.VideoCapture(str(Path(d) / "original.mp4"))
            for want in range(200):
                self.assertAlmostEqual(float(cap.read()[1].mean()), want, delta=4)
            cap.release()

    def test_checker_finds_wrong_speed_and_missing_rows(self):
        with tempfile.TemporaryDirectory() as d:
            self.record(Path(d), [i / 15 for i in range(100)], 25)     # really 15 fps, saved as 25
            self.assertIn("real time", " ".join(check(Path(d))[0]))
            path = Path(d) / "controls.csv"
            lines = path.read_text().splitlines()
            path.write_text("\n".join(lines[:50] + lines[53:]) + "\n")
            text = " ".join(check(Path(d))[0])
            self.assertIn("different lengths", text)
            self.assertIn("3 camera frames are missing", text)

    def test_recording_error_does_not_raise_or_hang(self):
        with tempfile.TemporaryDirectory() as d:
            rec = self.record(Path(d) / "does_not_exist", [0, 1, 2], 25)
            self.assertIn("Error", rec.error)


if __name__ == "__main__":
    unittest.main()


class StuckTest(unittest.TestCase):
    """25 Dec: the car stood against the mat edge with the motor on for 25 s."""

    def test_same_picture_while_driving_is_stuck(self):
        frame = sim_frame(0)
        mem = {}
        hits = [drive_car.stuck(mem, i / FPS, frame, 25) for i in range(int(2 * FPS))]
        self.assertFalse(any(hits[:int(1.4 * FPS)]))           # not too early
        self.assertTrue(hits[-1])

    def test_moving_picture_is_not_stuck(self):
        mem = {}
        hits = [drive_car.stuck(mem, i / FPS, sim_frame(i), 25) for i in range(80)]
        self.assertFalse(any(hits))

    def test_standing_still_on_purpose_is_not_stuck(self):
        frame = sim_frame(0)
        mem = {}
        self.assertFalse(any(drive_car.stuck(mem, i / FPS, frame, 0) for i in range(int(3 * FPS))))


class OffMatTest(unittest.TestCase):
    """25 Dec: the car drove 8 s beside the pink mat, following a line it saw on the mat."""

    def setUp(self):
        patch = mock.patch.dict(drive_car.CFG, {"mat_min_sat": 60})
        patch.start()
        self.addCleanup(patch.stop)

    def picture(self, pink_share):
        img = np.full((360, 640, 3), (150, 150, 150), np.uint8)              # grey floor
        img[:, :int(640 * (0.3 + 0.4 * pink_share))] = (180, 100, 230)     # pink mat on the left
        return img

    def test_on_the_mat_drives_on(self):
        mem = {}
        self.assertFalse(any(drive_car.off_mat(mem, self.picture(1.0), 20) for _ in range(60)))

    def test_beside_the_mat_stops_after_a_second(self):
        mem = {}
        drive_car.off_mat(mem, self.picture(1.0), 20)                      # it started on the mat
        hits = [drive_car.off_mat(mem, self.picture(0.4), 20) for _ in range(30)]
        self.assertFalse(any(hits[:20]))                                  # not at once
        self.assertTrue(hits[-1])

    def test_window_light_on_the_mat_does_not_stop_the_car(self):
        # race 135404, 27 Dec: a third of the mat in front looked pale (saturation 50-60), the car was stopped on the mat
        pale = np.full((360, 640, 3), (180, 100, 230), np.uint8)
        pale[:, 400:] = cv2.cvtColor(np.uint8([[[165, 55, 220]]]), cv2.COLOR_HSV2BGR)[0, 0]
        mem = {}
        drive_car.off_mat(mem, self.picture(1.0), 20)
        self.assertFalse(any(drive_car.off_mat(mem, pale, 20) for _ in range(60)))

    def test_white_track_is_not_checked(self):
        mem = {}
        with mock.patch.dict(drive_car.CFG, {"mat_min_sat": 0}):
            self.assertFalse(any(drive_car.off_mat(mem, self.picture(0.0), 20) for _ in range(60)))

    def test_grey_or_white_mat_never_arms_it(self):
        mem = {}
        self.assertFalse(any(drive_car.off_mat(mem, self.picture(0.0), 20) for _ in range(60)))


class ClockTest(unittest.TestCase):
    def test_laps_on_the_live_window(self):
        from drive_car import clock_text
        self.assertEqual(clock_text(12.34, []), "Time 12.3 s")
        self.assertEqual(clock_text(90, [40.0, 75.5]), "Time 90.0 s   Laps 2   Last 35.5 s")


class BadFramesTest(unittest.TestCase):
    """Lecture 15.11: ruin ~8% of the pictures (black / blurred) - the car must still stay in its lane."""

    def test_eight_percent_ruined_frames_stay_on_the_road(self):
        import simulator
        old = simulator.SIM["bad_frames"]
        simulator.SIM["bad_frames"] = 0.08
        try:
            res = simulator.race(25, "tape_oval", seed=3)
        finally:
            simulator.SIM["bad_frames"] = old
        self.assertEqual(res["off_track_frames"], 0)
        self.assertGreater(res["meters"], 1.0)
