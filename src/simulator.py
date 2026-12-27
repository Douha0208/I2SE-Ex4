"""FPV RC-car simulator that looks like the course track, driven by OUR controller.

What it simulates (KISS):
  * Track  : a white mat with black solid edge lines and a black dashed middle line
             (same look as the course videos), drawn as a top-down picture.
  * Camera : a low, wide-angle camera on the car (same image size as the real car,
             848x478). Each frame is the top-down picture seen in perspective.
  * Car    : simple "bicycle" model - wheel% turns the front wheels, speed% sets the
             speed. A small delay is added like the real WiFi link.

Every frame: render camera image -> lane.py finds the middle line -> controller gives
wheel%/speed% -> the car moves. Exactly the same code that will drive the real car.

Usage:
    python src/simulator.py                    # 60 s race -> output/sim_*
    python src/simulator.py --seconds 30 --show
    python src/simulator.py --track oval
Outputs: output/sim_raw.mp4 (camera), output/sim_overlay.mp4 (with yellow line + map),
         output/sim_controls.csv (time,frame,wheel,speed), and a summary in the terminal.
"""
from __future__ import annotations

import argparse
import csv
import math
from pathlib import Path

import cv2
import numpy as np

from config import load
from lane import CFG, LaneDetector, draw_overlay
from path_controller import make_controller
from recorder import line_word

# ------------------------------------------------------------------ settings --
SIM = {
    # image / camera (same as the real car's video)
    "width": 848, "height": 478, "fps": 25,
    # camera position, car and track sizes: config.json -> simulator (most are still estimates!)
    **load()["simulator"],
    "px_per_cm": 8,             # resolution of the top-down picture
    # realism
    "noise": 4.0,               # camera noise (gray levels)
    "blur": 3,                  # lens blur (odd number, 1 = none)
    # lecture 15.11: "spoil the picture with probability 8% (blurred / black) and check it still drives"
    "bad_frames": 0.0,          # share of frames that are ruined: half motion-blurred, half black (WiFi glitch)
}

# Track shapes: control points (cm) of the middle line on a 300x200 cm mat.
TRACKS = {
    # like demo2: a loop with an S-bend
    "s_loop": [(60, 170), (150, 170), (240, 170), (272, 140), (272, 60), (240, 30),
               (200, 30), (175, 55), (150, 95), (120, 100), (100, 70), (80, 35),
               (50, 40), (30, 80), (30, 140)],
    "oval": [(60, 170), (240, 170), (275, 135), (275, 65), (240, 30), (60, 30),
             (25, 65), (25, 135)],
    # the tape test track built at home (docs/tape_track_plan.svg): straights 60 cm, bends of radius 35 cm on the middle line
    "tape_oval": [(150, 65), (180, 65), (198, 70), (210, 82), (215, 100), (210, 118), (198, 130), (180, 135), (150, 135), (120, 135), (102, 130), (90, 118), (85, 100), (90, 82), (102, 70), (120, 65)],
    # never used for training, only to check the result (see train.py)
    "test_loop": [(274, 100), (240, 132), (200, 153), (150, 173), (88, 165), (60, 132),
                  (50, 100), (46, 64), (88, 35), (150, 37), (200, 47), (254, 64)],
}
MAT = (300, 200)        # cm
MARGIN = 60             # cm of floor around the mat


# ---------------------------------------------------------------------- track --
def closed_spline(pts, step_cm: float = 1.0) -> np.ndarray:
    """Smooth closed curve through the control points, resampled every step_cm."""
    p = np.array(pts, float)
    n = len(p)
    out = []
    for i in range(n):                                   # Catmull-Rom segments
        p0, p1, p2, p3 = p[i - 1], p[i], p[(i + 1) % n], p[(i + 2) % n]
        for t in np.linspace(0, 1, 30, endpoint=False):
            t2, t3 = t * t, t * t * t
            out.append(0.5 * (2 * p1 + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out = np.array(out)
    seg = np.linalg.norm(np.diff(np.vstack([out, out[:1]]), axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    total = s[-1]
    even = np.arange(0, total, step_cm)
    loop = np.vstack([out, out[:1]])
    return np.stack([np.interp(even, s, loop[:, 0]), np.interp(even, s, loop[:, 1])], 1)


class Track:
    def __init__(self, name: str, reverse: bool = False) -> None:
        self.points = TRACKS[name][::-1] if reverse else TRACKS[name]
        self.center = closed_spline(self.points) + MARGIN        # world cm (1 cm steps)
        d = np.gradient(self.center, axis=0)
        self.tangent = d / np.linalg.norm(d, axis=1, keepdims=True)
        self.normal = np.stack([-self.tangent[:, 1], self.tangent[:, 0]], 1)
        self.length = len(self.center)                           # cm
        self.texture = self._draw()

    def _draw(self) -> np.ndarray:
        k = SIM["px_per_cm"]
        w, h = (MAT[0] + 2 * MARGIN) * k, (MAT[1] + 2 * MARGIN) * k
        img = np.full((h, w, 3), (95, 105, 115), np.uint8)       # wooden-gray floor
        cv2.rectangle(img, (MARGIN * k, MARGIN * k), ((MARGIN + MAT[0]) * k, (MARGIN + MAT[1]) * k),
                      (238, 236, 232), -1)                       # white mat
        lw = max(1, round(SIM["line_cm"] * k))
        sh = 4                                                   # sub-pixel drawing
        def poly(pts):
            return [np.round(pts * k * (1 << sh)).astype(np.int32)]
        for side in (-1, 1):                                     # solid edge lines
            edge = self.center + side * SIM["road_half_cm"] * self.normal
            cv2.polylines(img, poly(edge), True, (25, 25, 25), lw, cv2.LINE_AA, sh)
        fine = closed_spline(self.points, 0.1) + MARGIN          # dashed middle line (1 mm steps)
        for start in np.arange(0, len(fine) / 10 - SIM["dash_cm"], SIM["dash_cm"] + SIM["gap_cm"]):
            seg = fine[round(start * 10):round((start + SIM["dash_cm"]) * 10) + 1]
            cv2.fillPoly(img, poly(self._ribbon(seg, SIM["line_cm"])), (25, 25, 25), cv2.LINE_AA, sh)
        return img

    @staticmethod
    def _ribbon(seg: np.ndarray, width: float) -> np.ndarray:
        """A curved strip with square ends (a thick cv2 line has round ends: wrong for short dashes)."""
        d = np.gradient(seg, axis=0)
        n = np.stack([-d[:, 1], d[:, 0]], 1) / np.linalg.norm(d, axis=1, keepdims=True) * width / 2
        return np.vstack([seg + n, (seg - n)[::-1]])

    def locate(self, x: float, y: float) -> tuple[int, float]:
        """Nearest middle-line index and signed distance from it (cm)."""
        d = self.center - (x, y)
        i = int(np.argmin((d * d).sum(1)))
        lateral = float(-(d[i] @ self.normal[i]))
        return i, lateral


# --------------------------------------------------------------------- camera --
class Camera:
    """Pinhole camera on the car. World: X right, Y down (like the picture), Z into the floor."""

    def __init__(self) -> None:
        w, h = SIM["width"], SIM["height"]
        ctl = load()["controller"]                               # same camera numbers as the real car
        f = ctl["focal"] * w
        self.K = np.array([[f, 0, w / 2], [0, f, h / 2], [0, 0, 1]])
        self.pitch = math.atan((0.5 - ctl["horizon"]) * h / f)
        self.horizon = int(ctl["horizon"] * h)
        # The dashes of this track, whatever is set for the real one:
        CFG.update(track_style="white", dash_step=(SIM["dash_cm"] + SIM["gap_cm"]) / SIM["cam_height_cm"])
        self.noise = np.random.normal(0, SIM["noise"], (2 * h, 2 * w, 3)).astype(np.int16)   # one big sheet
        # simple room above the horizon: light wall getting darker to the top
        g = np.linspace(150, 215, max(1, self.horizon + 6))[:, None, None]
        self.sky = np.repeat((g * np.array([1.0, 1.0, 0.97])).astype(np.uint8), w, axis=1)

    def render(self, texture: np.ndarray, x: float, y: float, theta: float) -> np.ndarray:
        cp, sp, ct, st = math.cos(self.pitch), math.sin(self.pitch), math.cos(theta), math.sin(theta)
        zc = np.array([ct * cp, st * cp, sp])                    # forward (pitched down)
        xc = np.array([-st, ct, 0.0])                            # right
        yc = np.cross(zc, xc)                                    # image-down
        R = np.stack([xc, yc, zc])
        C = np.array([x, y, -SIM["cam_height_cm"]])
        t = -R @ C
        k = SIM["px_per_cm"]
        H = self.K @ np.column_stack([R[:, 0], R[:, 1], t]) @ np.diag([1 / k, 1 / k, 1])
        img = cv2.warpPerspective(texture, H, (SIM["width"], SIM["height"]),
                                  flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT,
                                  borderValue=(95, 105, 115))
        img[: self.horizon + 6] = self.sky[: self.horizon + 6]
        if SIM["blur"] > 1:
            img = cv2.GaussianBlur(img, (SIM["blur"], SIM["blur"]), 0)
        if SIM["noise"] > 0:
            i, j = np.random.randint(SIM["height"]), np.random.randint(SIM["width"])     # random piece of it
            img = cv2.add(img, self.noise[i:i + SIM["height"], j:j + SIM["width"]], dtype=cv2.CV_8U)
        return img


# ------------------------------------------------------------------------ car --
class Car:
    def __init__(self, x: float, y: float, theta: float) -> None:
        self.x, self.y, self.theta, self.v = x, y, theta, 0.0

    def step(self, wheel: float, speed: float, dt: float) -> None:
        # Measured on the real car (25 Dec): full left drives a circle of radius turn_r_left_cm,
        # full right turn_r_right_cm. The car turns much less to the left than to the right.
        u = max(-1.0, min(1.0, (wheel - 50) / 50 + SIM.get("steer_bias", 0.0)))   # bias: a car that pulls to one side
        curvature = u / (SIM["turn_r_left_cm"] if u < 0 else SIM["turn_r_right_cm"])
        target_v = speed / 100 * SIM["max_speed_cms"]
        self.v += (target_v - self.v) * min(1.0, dt / SIM["motor_s"])
        self.x += self.v * math.cos(self.theta) * dt
        self.y += self.v * math.sin(self.theta) * dt
        self.theta += self.v * curvature * dt


def draw_map(track: Track, trail, car: Car, size=(240, 170)) -> np.ndarray:
    k = SIM["px_per_cm"]
    m = cv2.resize(track.texture, size, interpolation=cv2.INTER_AREA)
    sx, sy = size[0] / track.texture.shape[1] * k, size[1] / track.texture.shape[0] * k
    if len(trail) > 1:
        pts = np.array([(px * sx, py * sy) for px, py in trail], np.int32)
        cv2.polylines(m, [pts], False, (0, 160, 255), 1, cv2.LINE_AA)
    c = (int(car.x * sx), int(car.y * sy))
    tip = (int(c[0] + 10 * math.cos(car.theta)), int(c[1] + 10 * math.sin(car.theta)))
    cv2.arrowedLine(m, c, tip, (0, 0, 255), 2, tipLength=0.5)
    cv2.rectangle(m, (0, 0), (size[0] - 1, size[1] - 1), (0, 0, 0), 1)
    return m


# ----------------------------------------------------------------------- race --
def race(seconds: float, track_name: str, out_dir: Path | None = None, show: bool = False,
         stop_off_track: bool = True, seed: int | None = None, reverse: bool = False,
         max_speed: float = 100, start_off_cm: float = 0, view=None, stop=None) -> dict:
    """out_dir=None: no videos (much faster, for benchmark.py and train.py). view, stop: see drive_car.drive()."""
    np.random.seed(seed)                                        # same seed = same camera noise
    track, cam = Track(track_name, reverse), Camera()
    x0, y0 = track.center[0] + start_off_cm * track.normal[0]
    room = SIM["road_half_cm"] - SIM["car_width_cm"] / 2         # farther from the middle = a wheel is off
    car = Car(x0, y0, math.atan2(track.tangent[0][1], track.tangent[0][0]))
    det, ctrl = LaneDetector(), make_controller(max_speed)
    fps, w, h = SIM["fps"], SIM["width"], SIM["height"]
    dt = 1 / fps
    pending = [(50, 0)] * SIM["delay_frames"]                   # commands still "in the air"

    if out_dir:
        out_dir.mkdir(parents=True, exist_ok=True)
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        raw = cv2.VideoWriter(str(out_dir / "sim_raw.mp4"), fourcc, fps, (w, h))
        ovl = cv2.VideoWriter(str(out_dir / "sim_overlay.mp4"), fourcc, fps, (w, h))
        f = open(out_dir / "sim_controls.csv", "w", newline="")
        log = csv.writer(f)
        log.writerow(["time", "frame", "wheel", "speed"])

    last_i, _ = track.locate(car.x, car.y)
    progress, lap_start, laps, lap_times = 0, 0.0, 0, []
    off_frames, unseen, max_off, trail = 0, 0, 0.0, []
    sum_off, n_off = 0.0, 0
    frame_idx = 0
    for frame_idx in range(int(seconds * fps)):
        t = frame_idx * dt
        img = cam.render(track.texture, car.x, car.y, car.theta)
        if SIM["bad_frames"] > 0 and np.random.rand() < SIM["bad_frames"]:
            img = np.zeros_like(img) if np.random.rand() < 0.5 else cv2.blur(img, (41, 41))
        lane = det.detect(img)
        wheel, speed = ctrl.update(lane, w, h)
        speed = round(min(speed, max_speed))
        pending.append((wheel, speed))
        car.step(*pending.pop(0), dt)

        # progress, laps and off-track check (the "referee")
        i, lateral = track.locate(car.x, car.y)
        di = (i - last_i + track.length // 2) % track.length - track.length // 2
        progress += di
        last_i = i
        if progress >= (laps + 1) * track.length:
            laps += 1
            lap_times.append(t + dt - lap_start)
            lap_start = t + dt
        max_off = max(max_off, abs(lateral))
        sum_off, n_off = sum_off + abs(lateral), n_off + 1
        off = abs(lateral) > room
        off_frames += off
        unseen += lane.age > 0
        if off and stop_off_track and not out_dir:
            break
        if stop and stop():
            break
        if not out_dir and not show and not view:
            continue
        trail.append((car.x, car.y))

        vis = draw_overlay(img, lane, wheel, speed, ctrl.target)
        mp = draw_map(track, trail[-400:], car)
        vis[45:45 + mp.shape[0], 5:5 + mp.shape[1]] = mp
        info = f"lap {laps}  t={t:5.1f}s  off-center {lateral:+5.1f}cm" + ("  OFF TRACK!" if off else "")
        cv2.putText(vis, info, (5, 45 + mp.shape[0] + 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                    (0, 0, 255) if off else (0, 120, 0), 2, cv2.LINE_AA)
        if out_dir:
            raw.write(img)
            ovl.write(vis)
            log.writerow([f"{t:.3f}", frame_idx, wheel, speed])
        if view:
            view(lambda image=vis: image, wheel, speed, line_word(lane), laps)
        if show:
            cv2.imshow("simulator", vis)
            if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
                break
        if off and stop_off_track:
            break

    if out_dir:
        raw.release()
        ovl.release()
        f.close()
    if show:
        cv2.destroyAllWindows()
    return {"track": track_name, "track_length_m": track.length / 100, "seconds": (frame_idx + 1) * dt,
            "laps": laps, "lap_times_s": [round(x, 1) for x in lap_times],
            "off_track_frames": off_frames, "max_off_center_cm": round(max_off, 1), "mean_off_center_cm": round(sum_off / max(n_off, 1), 2), "room_cm": room,
            "meters": round(progress / 100, 2), "unseen_frames": unseen}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=60)
    ap.add_argument("--track", choices=list(TRACKS), default="s_loop")
    ap.add_argument("--out-dir", default="output")
    ap.add_argument("--show", action="store_true", help="show a live window")
    ap.add_argument("--keep-going", action="store_true", help="don't stop when the car leaves the road")
    ap.add_argument("--seed", type=int, help="repeat exactly the same race")
    ap.add_argument("--reverse", action="store_true", help="drive the track the other way round")
    ap.add_argument("--max-speed", type=float, default=100, help="speed cap %%, like in drive_car.py")
    ap.add_argument("--bad-frames", type=float, default=0.0,
                    help="share of ruined frames (black or blurred), e.g. 0.08 like the lecture asked")
    args = ap.parse_args()
    SIM["bad_frames"] = args.bad_frames
    res = race(args.seconds, args.track, Path(args.out_dir), args.show, not args.keep_going, args.seed,
               args.reverse, args.max_speed)
    print("Result:")
    for k, v in res.items():
        print(f"  {k}: {v}")
    print("PASS (>=1 lap, never off the road)" if res["laps"] >= 1 and res["off_track_frames"] == 0
          else "NOT YET")


if __name__ == "__main__":
    main()
