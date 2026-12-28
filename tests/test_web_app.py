"""The phone app over real HTTP, with a pretend car that has a live camera. The test plays the phone."""
import json
import re
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

import helpers  # noqa: F401  (finds src/)
import web_app
from car_link import CAR, THROTTLE_STOP
from lane import CFG
from test_hardware_tools import LiveCar


class Phone(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        p = mock.patch("builtins.print")
        p.start()
        self.addCleanup(p.stop)
        self.live = LiveCar()
        self.addCleanup(self.live.close)
        self.app = web_app.App(self.live.url, "127.0.0.1", self.live.car.port, tmp.name, "1234")
        self.server = web_app.Server(("127.0.0.1", 0), web_app.make_handler(self.app))
        threading.Thread(target=self.server.serve_forever, args=(0.05,), daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.addCleanup(self.finish)

    def finish(self):
        self.app.stop("test over")
        if self.app.thread:
            self.app.thread.join(15)

    def get(self, path):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.server.server_port}{path}", timeout=5) as r:
            return r.read()

    def post(self, path, **data):
        req = urllib.request.Request(f"http://127.0.0.1:{self.server.server_port}{path}", json.dumps(data).encode())
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def status(self):
        return json.loads(self.get("/status"))

    def start(self, mode, seconds=20, max_speed=40):
        code, answer = self.post("/start", pin="1234", mode=mode, seconds=seconds, max_speed=max_speed)
        self.assertEqual((code, answer), (200, {"ok": True}))

    def wait(self, condition, seconds=15):
        """Ask for the status all the time, like the page does."""
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            s = self.status()
            if condition(s):
                return s
            time.sleep(0.05)
        self.fail(f"waited too long, last status {s}")


class SafetyTest(Phone):
    """These use a detector that always sees a straight line, so that the car really drives."""

    def setUp(self):
        super().setUp()
        from lane import LaneDetector, LaneResult
        line = LaneResult([(320, 460), (320, 380), (320, 300), (320, 270)], [], True, 0)
        p = mock.patch.object(LaneDetector, "detect", lambda *_: line)
        p.start()
        self.addCleanup(p.stop)

    def test_drive_stop_and_save_the_result(self):
        self.start("car")
        self.wait(lambda s: s["state"] == "driving" and self.live.car.moving())
        self.assertEqual(self.post("/start", pin="1234", mode="car", seconds=5, max_speed=20)[0], 409)   # one at a time
        time.sleep(1.1)
        self.post("/lap", pin="1234")
        self.post("/lap", pin="1234")                               # double tap: still one lap
        name = self.app.runs()[0]["name"]
        with self.assertRaises(urllib.error.HTTPError):
            self.get(f"/runs/{name}/original.mp4")                  # no downloads while driving
        t0 = time.monotonic()
        self.assertEqual(self.post("/stop")[0], 200)                # no PIN needed
        stopped = self.live.car.wait(lambda: not self.live.car.moving(), 2)
        self.assertIsNotNone(stopped)
        self.assertLess(time.monotonic() - t0, 0.4)
        s = self.wait(lambda s: s["state"] == "ready")
        self.assertIn("stopped on the phone", s["message"])
        self.assertEqual((s["ask_result"], len(s["laps"])), (True, 1))
        time.sleep(0.3)
        self.assertEqual(self.status()["time"], s["time"])           # the clock stands still after the run
        self.assertLessEqual(max(p[2] for p in self.live.car.got), CAR["throttle_full"])
        self.assertEqual(self.post("/save", pin="1234", laps="Infinity", off=0)[0], 409)
        self.assertEqual(self.post("/save", pin="1234", laps=1, off=2, note="<b>x</b>")[0], 200)
        run = json.loads(self.get("/runs"))[0]
        self.assertEqual((run["name"], run["laps"], run["off"], len(run["lap_times_s"])), (name, 1, 2, 1))
        self.assertTrue(self.get(f"/runs/{name}/controls.csv").startswith(b"time,frame,wheel,speed"))
        self.assertFalse(self.status()["ask_result"])

    def test_phone_that_disappears_stops_the_car(self):
        self.start("car")
        self.wait(lambda s: self.live.car.moving())
        gone = time.monotonic()                                     # from here on: silence
        stopped = self.live.car.wait(lambda: not self.live.car.moving(), 8)
        self.assertIsNotNone(stopped)
        self.assertAlmostEqual(time.monotonic() - gone, web_app.PHONE_LOST_S, delta=0.6)
        self.app.thread.join(10)
        self.assertIn("no phone", self.status()["message"])

    def test_stop_while_connecting_never_drives(self):
        self.start("car")
        self.post("/stop")
        self.wait(lambda s: s["state"] == "ready")
        self.assertFalse([p for p in self.live.car.got if p[2] > THROTTLE_STOP])

    def test_frozen_camera_ends_the_run(self):
        self.start("car")
        self.wait(lambda s: self.live.car.moving())
        self.live.freeze = True
        s = self.wait(lambda s: s["state"] == "ready")
        self.assertIn("TRIPPED", s["message"])
        self.assertFalse(self.live.car.moving())


class AppTest(Phone):
    def test_look_sends_nothing_and_can_be_repeated(self):
        for _ in range(2):                                          # the second run needs the camera again
            self.start("look")
            self.wait(lambda s: s["frame"] > 5 and s["state"] == "driving")
            jpg = cv2.imdecode(np.frombuffer(self.get("/picture.jpg"), np.uint8), cv2.IMREAD_COLOR)
            self.assertEqual(jpg.shape[1], web_app.PICTURE_WIDTH)
            self.post("/stop")
            self.assertFalse(self.wait(lambda s: s["state"] == "ready")["ask_result"])
            time.sleep(1)                                           # a new folder name every second
        self.assertEqual(self.live.car.got, [])

    def test_simulator_runs_in_real_time_and_leaves_no_traces(self):
        before = dict(CFG)
        self.start("sim", seconds=30, max_speed=60)
        self.wait(lambda s: s["frame"] > 0)
        n, t = self.status()["frame"], time.monotonic()
        self.wait(lambda s: s["frame"] >= n + 60)
        self.assertGreater(time.monotonic() - t, 2.0)               # 60 frames are 2.4 s
        self.assertTrue(any(self.status()["speed"] > 0 or time.sleep(0.1) for _ in range(10)))   # (a bend may coast a frame)
        self.post("/stop")
        self.assertIn("Simulator", self.wait(lambda s: s["state"] == "ready")["message"])
        self.assertEqual(dict(CFG), before)
        self.assertEqual(self.live.car.got, [])

    def test_wrong_pin_and_bad_requests(self):
        ok = {"pin": "1234", "mode": "car", "seconds": 5, "max_speed": 20}
        for change, code in (({"pin": "0"}, 403), ({"mode": "fly"}, 409), ({"seconds": 9999}, 409), ({"max_speed": 100}, 409),
                             ({"seconds": "abc"}, 400), ({"max_speed": None}, 400), ({"seconds": float("nan")}, 409)):
            self.assertEqual(self.post("/start", **{**ok, **change})[0], code, change)
        self.assertEqual(self.post("/save", pin="1234", laps=1, off=0)[0], 409)
        self.assertEqual(self.live.car.got, [])

    def test_no_way_out_of_the_output_folder(self):
        for path in ("/runs/../config.json", "/runs/race_x/overlay.mp4", "/config.json", "/runs/..%2f/controls.csv"):
            with self.assertRaises(urllib.error.HTTPError) as e:
                self.get(path)
            self.assertEqual(e.exception.code, 404)

    def test_camera_not_found_is_explained(self):
        self.app.source = "http://127.0.0.1:9/nothing"
        self.start("car")
        self.assertIn("Cannot open the camera", self.wait(lambda s: s["state"] == "ready")["message"])
        self.assertEqual(self.live.car.got, [])

    def test_page_needs_no_internet_and_knows_every_address(self):
        page = self.get("/").decode()
        self.assertNotRegex(page, r"(src|href)=[\"']?(https?:)?//")
        for path in re.findall(r"(?:ask|command|fetch)\(\"(/\w+)\"", page):
            self.assertIn(f'"{path}"', Path(web_app.__file__).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
