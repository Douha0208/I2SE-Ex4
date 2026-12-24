"""hw_check, calibrate, config set/ready, review_run - with a pretend car that has a live camera."""
import argparse
import json
import math
import shutil
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

from helpers import FakeCar
import calibrate
import config
import drive_car
import hw_check
import review_run
from car_link import CAR, THROTTLE_STOP


class LiveCar:
    """A fake car with a live network camera. The picture moves DELAY seconds after the throttle."""
    DELAY = 0.20

    def __init__(self):
        self.car, self.freeze, self.last = FakeCar(), False, None
        noise = np.random.default_rng(0).integers(0, 255, (60, 200, 3), np.uint8)
        scene, live = cv2.resize(noise, (2000, 480), interpolation=cv2.INTER_CUBIC), self

        class Stream(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=f")
                self.end_headers()
                x, following = 0, time.monotonic()
                try:
                    while True:
                        if live.freeze:
                            time.sleep(0.05)
                            continue
                        then = time.monotonic() - live.DELAY
                        old = [p for p in live.car.got if p[0] <= then]
                        x += 8 if old and old[-1][2] > THROTTLE_STOP else 0
                        jpg = cv2.imencode(".jpg", scene[:, x % 1300:x % 1300 + 640])[1].tobytes()
                        self.wfile.write(b"--f\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n%s\r\n" % (len(jpg), jpg))
                        following += 0.04
                        time.sleep(max(0, following - time.monotonic()))
                except OSError:
                    pass

            def log_message(self, *_):
                pass
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Stream)
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_port}/live.mjpg"

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.car.close()


class WithWindow(unittest.TestCase):
    """The tests have no screen: replace the window, and press keys with self.press."""

    def setUp(self):
        self.press, tmp = lambda: 255, tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        for p in (mock.patch.object(cv2, "imshow"), mock.patch.object(cv2, "destroyAllWindows"),
                  mock.patch.object(cv2, "waitKey", lambda ms: (time.sleep(ms / 1000), self.press())[1]),
                  mock.patch("builtins.input", lambda *_: "y"), mock.patch("builtins.print")):
            p.start()
            self.addCleanup(p.stop)

    def args(self, car, **more):
        return argparse.Namespace(**{"car_ip": "127.0.0.1", "port": car.port, "speed": 40, "seconds": 0.4, "wheel": 50,
                                     "times": 5, "watch": 1.0, "no_clicks": True, "out_dir": str(self.dir), **more})


class MoveTest(WithWindow):
    def setUp(self):
        super().setUp()
        self.car = FakeCar()
        self.addCleanup(self.car.close)

    def test_moves_and_always_stops(self):
        hw_check.move(self.args(self.car), [("a", 64, THROTTLE_STOP, 0.3), ("b", 128, 134, 0.4)])
        sent = [p[1:] for p in self.car.got]
        self.assertIn((64, 128), sent)
        self.assertIn((128, 134), sent)
        self.assertEqual(sent[-10:], [(CAR["steering_center"], 128)] * 10)

    def test_space_stops_at_once(self):
        self.press = lambda: ord(" ") if self.car.moving() else 255
        t0 = time.monotonic()
        with self.assertRaises(hw_check.Stopped):
            hw_check.move(self.args(self.car), [("go", 128, 134, 20)])
        self.assertLess(time.monotonic() - t0, 5)
        self.assertEqual(self.car.got[-1][1:], (CAR["steering_center"], 128))

    def test_throttle_finds_the_value_and_goes_up_step_by_step(self):
        self.press = lambda: ord("m") if self.car.got and self.car.got[-1][2] >= 131 else 255
        self.assertEqual(hw_check.throttle(self.args(self.car)), 131)
        values = [p[2] for p in self.car.got if p[2] != THROTTLE_STOP]
        self.assertEqual(sorted(set(values)), [129, 130, 131])

    def test_stops_guide(self):
        phase = {"n": 0}
        real_move = hw_check.move

        def move(*a, **k):
            phase["n"] += 1
            return real_move(*a, **k)
        self.press = lambda: ord(" ") if phase["n"] >= 2 and self.car.moving() else 255
        with mock.patch.object(hw_check, "move", move):
            results = hw_check.stops(self.args(self.car))
        self.assertEqual(len(results), 5)
        t = [(p[0], p[2] > THROTTLE_STOP) for p in self.car.got]
        drives = sum(b and not a for (_, a), (_, b) in zip(t, t[1:]))
        self.assertGreaterEqual(drives, 5)                  # it really drove in every part ...
        self.assertFalse(self.car.moving())                 # ... and stopped
        start, longest = None, 0
        for when, moving in t:
            start = (start or when) if moving else None
            longest = max(longest, when - start) if start else longest
        self.assertLess(longest, 2.9)                       # 2 s driving + the frozen / crashed program's rest


class LiveCameraTest(WithWindow):
    def setUp(self):
        super().setUp()
        self.live = LiveCar()
        self.addCleanup(self.live.close)

    def test_camera_check(self):
        hw_check.camera(self.args(self.live.car, source=self.live.url))
        self.assertEqual(cv2.imread(str(self.dir / "hw_camera.png")).shape, (480, 640, 3))

    def test_delay_is_measured_right(self):
        got = hw_check.delay(self.args(self.live.car, source=self.live.url))
        self.assertIsNotNone(got)
        # the true delay, plus waiting for the next packet (0-50 ms) and the next frame (0-40 ms)
        self.assertGreater(got, LiveCar.DELAY - 0.03)
        self.assertLess(got, LiveCar.DELAY + 0.13)

    def test_live_camera_that_freezes_ends_the_run(self):
        threading.Timer(6, lambda: setattr(self.live, "freeze", True)).start()
        argv = ["drive_car.py", "--source", self.live.url, "--car-ip", "127.0.0.1", "--port", str(self.live.car.port),
                "--out-dir", str(self.dir), "--seconds", "20"]
        t0 = time.monotonic()
        with mock.patch.object(sys, "argv", argv):
            self.assertEqual(drive_car.main(), 2)
        self.assertLess(time.monotonic() - t0, 15)
        self.assertEqual(self.live.car.got[-1][2], THROTTLE_STOP)


class ConfigSetTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "config.json"
        shutil.copy(config.CONFIG_FILE, self.path)
        p = mock.patch("builtins.print")
        p.start()
        self.addCleanup(p.stop)

    def test_every_setting_can_be_set_and_nothing_else_changes(self):
        for section, group in config.read_entries(self.path).items():
            for key, e in group.items():
                before = config.read_entries(self.path)
                text = e["value"] if isinstance(e["value"], str) else json.dumps(e["value"])
                config.set_value(f"{section}.{key}", text, "measured", self.path)
                before[section][key]["source"] = "measured"
                self.assertEqual(config.read_entries(self.path), before)
        self.assertEqual(config.not_ready(self.path), [])

    def test_bad_values_change_nothing(self):
        before = self.path.read_text(encoding="utf-8")
        for name, text in (("car.throttle_start", "200"), ("car.nothing", "1"), ("gain", "1"), ("car.throttle_start", '"x"'),
                           ("car.invert_steering", "1"), ("controller.horizon", "5"), ("car.port", "abc")):
            with self.assertRaises(ValueError):
                config.set_value(name, text, "measured", self.path)
        self.assertEqual(self.path.read_text(encoding="utf-8"), before)


class CalculationTest(unittest.TestCase):
    OLD = {"simulator": {"wheelbase_cm": 10.0, "cam_height_cm": 5.0}}

    def test_calibrate(self):
        # invented numbers with a known answer: 50 cm/s at 40%; radius 20 and 25 cm with a 10 cm wheelbase
        m = {"speed": 40, "t1": 1, "d1": 30, "t2": 3, "d2": 130, "left_circle": 40, "right_circle": 50, "wheelbase": 10,
             "dash": 2, "gap": 3, "cam_height": 6, "road": 20}
        got, notes = calibrate.calculate(m, self.OLD)
        self.assertEqual(got["simulator.max_speed_cms"], 125)
        self.assertAlmostEqual(got["simulator.max_steer_deg"], math.degrees(math.atan(10 / 25)), places=1)
        self.assertAlmostEqual(got["controller.dash_step"], 5 / 6, places=3)
        self.assertEqual(got["simulator.road_half_cm"], 10)
        self.assertTrue(any("differ" in n for n in notes))
        self.assertEqual(calibrate.calculate({}, self.OLD), ({}, []))
        with self.assertRaises(ValueError):
            calibrate.calculate({**m, "d2": 20}, self.OLD)

    def test_lens(self):
        self.assertEqual(hw_check.lens_from_clicks((800, 480), 216, 200, 600, 30, 30),
                         {"controller.horizon": 0.45, "controller.focal": 0.5})
        self.assertEqual(hw_check.lens_from_clicks((800, 480)), {})

    def test_no_motion_is_not_a_delay(self):
        rng = np.random.default_rng(0)
        still = [rng.integers(100, 110, (90, 160, 3), np.uint8) for _ in range(60)]
        self.assertIsNone(hw_check.first_motion([i / 25 for i in range(60)], still, 1.0))


class ReviewTest(unittest.TestCase):
    def test_numbers(self):
        with tempfile.TemporaryDirectory() as d:
            lines = ["time,frame,wheel,speed,processed,line"]
            for i in range(100):
                lines.append(f"{i / 25:.3f},{i},{50 + 10 * (i % 2)},40,1,{'lost' if 50 <= i < 65 else 'seen'}")
            (Path(d) / "controls.csv").write_text("\n".join(lines))
            r = review_run.numbers(Path(d))
        self.assertEqual((r["line_seen_percent"], r["longest_unseen_frames"], r["mean_speed"], r["wheel_zigzag"]), (85.0, 15, 40, 10))
        self.assertEqual(len(review_run.hints(r)), 2)


if __name__ == "__main__":
    unittest.main()
