"""Drive the real FPV RC car autonomously (no human in the loop).

    car camera --RTSP--> [lane.py: middle line -> wheel%/speed%] --> [car_link.py: watchdog] --UDP--> car

Car address, protocol numbers, speed cap and safety times are in config.json.

Usage (computer connected to the car's WiFi):
    python src/drive_car.py --dry-run --show   # look only: no commands sent (do this first!)
    python src/drive_car.py --show             # drive for 60 s, not faster than speed_cap
Test without a car (fake camera + fake car on this computer):
    python src/fake_car.py                                            # terminal 1
    python src/drive_car.py --source videos/7.mp4 --car-ip 127.0.0.1  # terminal 2

Safety:
  * Ctrl+C, or SPACE / Q in the window (--show), stops the car immediately.
  * A separate watchdog process stops the car if frames or commands get old, even if this
    program freezes or crashes (see car_link.py). After a serious failure the run ends;
    the car never starts again by itself.
  * Lift the car off the ground for the first test!

Every run is recorded in output/race_<time>/: original.mp4, overlay.mp4, controls.csv
(see recorder.py; check it with: python src/check_recording.py output/race_<time>).
"""
from __future__ import annotations

import argparse
import os
import shutil
import threading
import time
from collections import deque
from functools import partial
from pathlib import Path

import cv2
import numpy as np

from car_link import CAR, CarLink, to_car_bytes
from config import CONFIG_FILE, load, not_ready
from lane import CFG, LaneDetector, draw_overlay
from path_controller import make_controller
from recorder import Recorder, line_word

WARM_UP_S = 2.0                                 # look at the live stream this long before driving


class Camera:
    """Reads frames in a background thread. The controller uses only the newest one (no lag
    build-up); the frames in between are handed over too, for the recording.
    For a video file it plays at the file's real speed, like a live camera."""

    def __init__(self, source: str) -> None:
        self.is_file = Path(source).exists()
        if not self.is_file and "OPENCV_FFMPEG_CAPTURE_OPTIONS" not in os.environ:
            # Live stream: ask FFmpeg not to keep a buffer of its own. On 25 Dec the delay from a
            # command to the picture was 0.57 s. LOW_DELAY=0 switches this off.
            if os.environ.get("LOW_DELAY", "1") != "0":
                os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "fflags;nobuffer|flags;low_delay|max_delay;0"
        # FAST_VIDEO=1: decode with one thread. By default FFmpeg uses one thread per CPU core and holds back
        # one picture for each: 0.28 s on 8 cores, measured with a local test stream (26 Dec). Off until it is
        # measured on the car (FAST_VIDEO=1 ./go.sh delay), because less delay changes how the car steers.
        if not self.is_file and os.environ.get("FAST_VIDEO") == "1":
            self.cap = cv2.VideoCapture(source, cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
        else:
            self.cap = cv2.VideoCapture(source)
        if not self.cap.isOpened():
            raise SystemExit(f"Cannot open the camera / video: {source}\n"
                             "Are you connected to the car's WiFi? Try the URL in VLC.")
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        self.fps = self.cap.get(cv2.CAP_PROP_FPS) or 25.0
        if not 5 <= self.fps <= 60:
            self.fps = 25.0
        self.ended = self._closing = False
        self._new: deque = deque(maxlen=60)     # (frame number, arrival time, image)
        self._lock = threading.Lock()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        if not self.is_file:                    # a file starts to play in warm_up, a live camera is always on
            self._thread.start()

    def _loop(self) -> None:
        t0, n = time.monotonic(), 0
        while not self._closing:
            ok, f = self.cap.read()
            if not ok:
                break
            if self.is_file:                       # play the file in real time
                time.sleep(max(0.0, t0 + n / self.fps - time.monotonic()))
            with self._lock:
                self._new.append((n, time.monotonic(), f))
            n += 1
        self.ended = True
        self.cap.release()

    def close(self) -> None:
        """Let go of the camera, so that the next run can open it again."""
        self._closing = True
        if self._thread.is_alive():
            self._thread.join(timeout=2)

    def take_new(self) -> list:
        """All frames since the last call, oldest first (empty list = nothing new)."""
        with self._lock:
            frames = list(self._new)
            self._new.clear()
        return frames

    def warm_up(self) -> None:
        """Prepare the detector; live stream: throw away old frames and measure the real frame rate."""
        LaneDetector().detect(np.zeros((478, 848, 3), np.uint8))     # the first call is slow (0.3 s on Windows)
        if self.is_file:
            self._thread.start()
            return
        time.sleep(0.5)
        self.take_new()
        time.sleep(WARM_UP_S)
        got = self.take_new()
        if len(got) < 5:
            raise SystemExit("The camera stream is open but (almost) no frames arrive. Not driving.")
        real = (len(got) - 1) / (got[-1][1] - got[0][1])
        print(f"Camera: {got[-1][2].shape[1]}x{got[-1][2].shape[0]}, says {self.fps:.1f} fps, measured {real:.1f} fps")
        if abs(real - self.fps) > 0.1 * self.fps:  # the stream's own number can be wrong
            self.fps = real


STUCK_DIFF = 2.0      # mean grey change (0..255) in STUCK_S seconds; real driving gave 8 or more, a stuck car 0.3-1.6
STUCK_S = 1.0


def stuck(mem: dict, t: float, frame, speed: float) -> bool:
    """True when the motor has been pushing for STUCK_S + 0.5 s but the picture stays the same.
    On 25 Dec the car stood against the mat edge with the motor on for 25 s."""
    if speed <= 0:                       # standing; short coasting gaps (crawl in a bend) do not count
        mem.setdefault("zero", t)
        if t - mem["zero"] > 0.5:
            mem.clear()
        return False
    mem.pop("zero", None)
    g = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (64, 36), interpolation=cv2.INTER_AREA).astype(np.int16)
    mem.setdefault("since", t)
    pics = mem.setdefault("pics", [])
    pics.append((t, g))
    while len(pics) > 1 and t - pics[1][0] >= STUCK_S:           # keep the newest picture that is old enough
        pics.pop(0)
    if t - mem["since"] < STUCK_S + 0.5 or t - pics[0][0] < STUCK_S:
        return False
    return float(np.mean(np.abs(g - pics[0][1]))) < STUCK_DIFF


def off_mat(mem: dict, frame, speed: float) -> bool:
    """Colored mat only (controller.mat_min_sat > 0): True when, over the last second of driving, the
    floor right in front of the car was mostly not mat color. On 25 Dec the car drove 8 s beside the mat,
    still following a line it saw on the mat. Pink right in front: on the mat 0.73..1.0, beside it about 0.5."""
    if CFG["mat_min_sat"] <= 0 or speed <= 0:          # coasting frames (crawl) keep what was seen
        return False
    h, w = frame.shape[:2]
    sat = cv2.cvtColor(frame[int(h * 0.88):, int(w * 0.3):int(w * 0.7)], cv2.COLOR_BGR2HSV)[..., 1]
    pink = float(np.mean(sat > min(CFG["mat_min_sat"], OFF_MAT_SAT)))
    mem["armed"] = mem.get("armed", False) or pink > 0.9         # only after we stood on a colored mat
    seen = mem.setdefault("seen", deque(maxlen=OFF_MAT_FRAMES))
    seen.append(pink)
    return mem["armed"] and len(seen) == OFF_MAT_FRAMES and sum(seen) / OFF_MAT_FRAMES < OFF_MAT_PINK


OFF_MAT_FRAMES = 25   # about 1 s
# 27 Dec: window light on the ribbed mat gave 0.67 with color limit 60 and share 0.7, and the car was stopped on the mat
# (race 135404). With these limits the mat gave 0.68 or more in all runs, the floor tiles 0.21 or less.
OFF_MAT_SAT = 50      # this colorful (0..255) still counts as mat here; paler than the detector's mat_min_sat
OFF_MAT_PINK = 0.6    # share of mat color in front of the car, averaged


def clock_text(now: float, laps: list) -> str:
    """The race clock on the live window. laps = race time at the end of every lap."""
    if not laps:
        return f"Time {now:.1f} s"
    return f"Time {now:.1f} s   Laps {len(laps)}   Last {laps[-1] - (laps[-2] if len(laps) > 1 else 0):.1f} s"


def drive(cam: Camera, link: CarLink, rec: Recorder, seconds: float, speed_cap: float,
          invert: bool, show: bool, style: str | None = None, view=None, stop=None) -> str:
    """The control loop. Returns why it ended.
    For the web app: view(make_picture, wheel, speed, line) is told about every used frame;
    stop() is asked all the time and returns a reason to stop, or an empty string."""
    det, ctrl = LaneDetector(style), make_controller(speed_cap)
    last = None                                                  # (lane, wheel, speed) in force
    thumbs = {}                                                  # for stuck(): pictures while driving
    beside = {}                                                  # for off_mat()
    laps: list = []                                              # race time at every ENTER (start line crossed)
    t_start = time.monotonic()
    while time.monotonic() - t_start < seconds:
        if link.tripped():
            return link.tripped()
        if stop and (reason := stop()):
            return reason
        new = cam.take_new()
        if not new:
            if cam.ended:
                return "video ended"
            time.sleep(0.002)                                    # the watchdog handles a frozen camera
            continue
        *skipped, (fid, t_frame, frame) = new
        lane = det.detect(frame)
        h, w = frame.shape[:2]
        wheel, speed = ctrl.update(lane, w, h, frames=len(skipped) + 1)
        speed = round(min(speed, speed_cap))
        if off_mat(beside, frame, speed):
            link.set(*to_car_bytes(50, 0, invert), frame_age=0.0)
            return "STOPPED: the car is not on the mat any more"
        if stuck(thumbs, t_frame, frame, speed):
            link.set(*to_car_bytes(50, 0, invert), frame_age=0.0)
            return "STOPPED: the picture does not change while driving (car stuck?)"
        link.set(*to_car_bytes(wheel, speed, invert), frame_age=time.monotonic() - t_frame)

        for s_id, s_t, s_frame in skipped:
            if last is not None:                                 # frames before the first command: not part of the run
                rec.add(s_id, s_t, s_frame, *last, None, processed=False)
        rec.add(fid, t_frame, frame, lane, wheel, speed, ctrl.target, processed=True)
        last = (lane, wheel, speed)
        if view:
            view(partial(draw_overlay, frame, lane, wheel, speed, ctrl.target), wheel, speed, line_word(lane))
        if show:
            picture = draw_overlay(frame, lane, wheel, speed, ctrl.target)
            cv2.putText(picture, clock_text(time.monotonic() - t_start, laps), (12, h - 16),
                        cv2.FONT_HERSHEY_SIMPLEX, w / 1000, (255, 255, 255), max(1, w // 450), cv2.LINE_AA)
            cv2.imshow("drive_car (SPACE/Q = stop, ENTER = lap)", picture)
            pressed = cv2.waitKey(1) & 0xFF
            if pressed in (ord(" "), ord("q"), 27):
                return "stopped by key"
            if pressed in (13, 10, ord("l")):                    # the car just crossed the start line
                now = time.monotonic() - t_start
                if now - (laps[-1] if laps else 0) > 3:          # not twice for one crossing
                    print(f"Lap {len(laps) + 1}: {now - (laps[-1] if laps else 0):.1f} s")
                    laps.append(now)
    return "time is up"


def run_car(source: str, car_ip: str, port: int, seconds: float, max_speed: float, invert: bool | None = None,
            dry_run: bool = False, show: bool = False, style: str | None = None, out_dir: str = "output",
            view=None, stop=None) -> dict:
    """One complete recorded run. Used by the command line and by web_app.py."""
    CAR.update(load()["car"])                                    # config.json may have changed since the last run,
    CFG.update(load()["controller"])                             # and the simulator changes some of these numbers
    invert = CAR["invert_steering"] if invert is None else invert
    if not_ready() and not dry_run:
        print("NOTE: not measured on our car yet: " + ", ".join(not_ready()) + " (see docs/WINDOWS_HARDWARE_TEST.md)")
    cam = Camera(source)
    run_dir = Path(out_dir) / time.strftime("race_%Y%m%d_%H%M%S")
    run_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy(CONFIG_FILE, run_dir / "config.json")                            # remember the settings of this run
    link = CarLink(car_ip, port, dry_run)
    rec, reason, t0 = None, "error", time.monotonic()
    try:
        cam.warm_up()
        rec = Recorder(run_dir, cam.fps)
        print(f"{'DRY RUN - no commands sent. ' if dry_run else ''}Driving for {seconds:.0f} s"
              f" (max speed {max_speed:.0f}%). Ctrl+C to stop. Recording to {run_dir}")
        t0 = time.monotonic()
        reason = drive(cam, link, rec, seconds, max_speed, invert, show, style, view, stop)
    except KeyboardInterrupt:
        reason = "stopped by Ctrl+C"
    finally:
        dur = time.monotonic() - t0
        stopped = link.stop_car()                                # ALWAYS stop the car, before anything else
        if not stopped:
            print("WARNING: no STOP packet could be sent - the car may still move! Pick it up / switch it off.")
        if rec is not None:
            rec.close()
        cam.close()
        if show:
            cv2.destroyAllWindows()
    print(f"Stopped ({reason}). {dur:.1f} s, {link.sent} packets sent.")
    result = {"code": 0, "reason": reason, "seconds": dur, "stopped": stopped, "run_dir": run_dir if rec else None}
    if rec is None:
        return result                                            # stopped before driving started
    print(f"Recorded {rec.rows} frames, {rec.lost} lost{', ERROR: ' + rec.error if rec.error else ''}.\n-> {run_dir}")
    if reason.startswith("TRIPPED"):
        print("This was a safety stop. Check the car, the WiFi and the battery, then start again yourself.")
        result["code"] = 2
    return result


def main() -> int:
    ap = argparse.ArgumentParser(description="Autonomous driving of the FPV RC car")
    ap.add_argument("--source", default=CAR["video_url"], help="RTSP URL of the car, or a video file")
    ap.add_argument("--car-ip", default=CAR["ip"])
    ap.add_argument("--port", type=int, default=CAR["port"])
    ap.add_argument("--seconds", type=float, default=60, help="race length")
    ap.add_argument("--max-speed", type=float, default=CAR["speed_cap"], help="cap speed%% (default: config.json)")
    ap.add_argument("--invert-steering", action="store_true", default=CAR["invert_steering"],
                    help="if the car turns the wrong way")
    ap.add_argument("--dry-run", action="store_true", help="do not send any command to the car")
    ap.add_argument("--show", action="store_true", help="show a live window (SPACE/Q = stop)")
    ap.add_argument("--style", choices=("white", "dark"), help="track style (default: config.json)")
    ap.add_argument("--out-dir", default="output")
    args = ap.parse_args()

    return run_car(args.source, args.car_ip, args.port, args.seconds, args.max_speed, args.invert_steering, args.dry_run,
                   args.show, args.style, args.out_dir)["code"]


if __name__ == "__main__":
    raise SystemExit(main())
