"""Lane-center detection + simple steering/speed controller for an FPV RC car.

KISS pipeline (one frame in -> wheel% and speed% out):
  1. Take the bottom part of the image (the road right in front of the car).
  2. Make a mask of the lane-line pixels (bright / white / yellow tape).
  3. On a few horizontal scan-lines find the left and right lane edge.
  4. Middle line = midpoint between the edges (yellow in the overlay).
  5. Controller: how far the middle line is from the image center -> wheel%,
     and the sharper the turn -> the lower the speed%.

Conventions (same as the assignment example):
  wheel 50% = straight, >50% = right, <50% = left (55% = a bit right).
  speed 0% = stop, 100% = max forward (no reverse).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np

# ---------------------------------------------------------------- settings --
# Tune these to the real track (open a frame and look at the mask with --debug).
CFG = {
    "roi_top": 0.55,          # use the image from 55% height down to the bottom
    "n_scanlines": 10,        # how many horizontal rows we sample
    "v_min": 170,             # line pixels: brightness (HSV V) at least this
    "s_max": 70,              # ...and low saturation (white)  -- OR --
    "yellow_h": (15, 40),     # ...a yellow hue
    "min_pixels": 3,          # a row needs this many line pixels to count
    "kp": 1.3,                # steering gain on lateral offset
    "kh": 0.6,                # steering gain on heading (line slope)
    "speed_max": 60,          # % on a straight
    "speed_min": 30,          # % in the sharpest turn
    "smooth": 0.5,            # 0 = no smoothing, 0.9 = very smooth
}


@dataclass
class LaneResult:
    center_pts: list[tuple[int, int]]      # (x, y) points of the middle line
    left_pts: list[tuple[int, int]]
    right_pts: list[tuple[int, int]]
    ok: bool                               # did we see the lane at all?


def line_mask(frame: np.ndarray) -> np.ndarray:
    """Binary mask (255 = lane-line pixel)."""
    hsv = cv2.cvtColor(cv2.GaussianBlur(frame, (5, 5), 0), cv2.COLOR_BGR2HSV)
    h, s, v = cv2.split(hsv)
    white = (v >= CFG["v_min"]) & (s <= CFG["s_max"])
    yellow = (h >= CFG["yellow_h"][0]) & (h <= CFG["yellow_h"][1]) & (s > 80) & (v > 100)
    mask = (white | yellow).astype(np.uint8) * 255
    return cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))


@dataclass
class LaneDetector:
    lane_half_width: float | None = None   # learned in pixels, used when one side is missing
    last_center_x: float | None = None

    def detect(self, frame: np.ndarray) -> LaneResult:
        hgt, wid = frame.shape[:2]
        mask = line_mask(frame)
        y0 = int(hgt * CFG["roi_top"])
        rows = np.linspace(hgt - 5, y0, CFG["n_scanlines"]).astype(int)
        split = self.last_center_x if self.last_center_x is not None else wid / 2

        left, right, center = [], [], []
        for y in rows:
            xs = np.flatnonzero(mask[y])
            lx = xs[xs < split]
            rx = xs[xs >= split]
            l = int(lx.max()) if len(lx) >= CFG["min_pixels"] else None
            r = int(rx.min()) if len(rx) >= CFG["min_pixels"] else None
            if l is not None:
                left.append((l, y))
            if r is not None:
                right.append((r, y))
            if l is not None and r is not None:
                cx = (l + r) / 2
                half = (r - l) / 2
                self.lane_half_width = half if self.lane_half_width is None else 0.9 * self.lane_half_width + 0.1 * half
            elif self.lane_half_width is not None and l is not None:
                cx = l + self.lane_half_width
            elif self.lane_half_width is not None and r is not None:
                cx = r - self.lane_half_width
            else:
                continue
            center.append((int(cx), int(y)))
            split = cx  # follow the lane upward through curves

        if center:
            self.last_center_x = float(np.mean([c[0] for c in center[:3]]))
        return LaneResult(center, left, right, ok=len(center) >= 2)


@dataclass
class Controller:
    wheel: float = 50.0
    speed: float = 0.0
    _hist: list = field(default_factory=list)

    def update(self, lane: LaneResult, width: int) -> tuple[int, int]:
        if not lane.ok:
            # Lost the lane: keep last wheel, slow down (safe default).
            self.speed = max(0.0, self.speed * 0.8)
            return round(self.wheel), round(self.speed)

        xs = np.array([p[0] for p in lane.center_pts], float)
        ys = np.array([p[1] for p in lane.center_pts], float)
        a, b = np.polyfit(ys, xs, 1)                  # x = a*y + b
        x_near = a * ys.max() + b
        offset = (x_near - width / 2) / (width / 2)   # -1 left .. +1 right
        heading = -a                                  # line leaning right as it goes up -> turn right
        steer = float(np.clip(CFG["kp"] * offset + CFG["kh"] * heading, -1, 1))

        wheel = 50 + 50 * steer
        speed = CFG["speed_max"] - (CFG["speed_max"] - CFG["speed_min"]) * abs(steer)
        k = CFG["smooth"]
        self.wheel = k * self.wheel + (1 - k) * wheel
        self.speed = k * self.speed + (1 - k) * speed
        return round(self.wheel), round(self.speed)


def draw_overlay(frame: np.ndarray, lane: LaneResult, wheel: int, speed: int) -> np.ndarray:
    out = frame.copy()
    hgt, wid = out.shape[:2]
    cv2.line(out, (wid // 2, hgt), (wid // 2, int(hgt * CFG["roi_top"])), (200, 200, 200), 1)
    for p in lane.left_pts + lane.right_pts:
        cv2.circle(out, p, 3, (255, 120, 0), -1)
    if len(lane.center_pts) >= 2:
        cv2.polylines(out, [np.array(lane.center_pts, np.int32)], False, (0, 255, 255), 4)  # yellow
    color = (0, 255, 0) if lane.ok else (0, 0, 255)
    cv2.rectangle(out, (0, 0), (wid, 40), (0, 0, 0), -1)
    cv2.putText(out, f"Wheel: {wheel}%   Speed: {speed}%", (10, 28),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)
    # small steering bar: 0% left .. 100% right
    bx, bw = wid - 170, 150
    cv2.rectangle(out, (bx, 12), (bx + bw, 28), (255, 255, 255), 1)
    cv2.line(out, (bx + bw // 2, 8), (bx + bw // 2, 32), (255, 255, 255), 1)
    cv2.circle(out, (bx + int(bw * wheel / 100), 20), 6, color, -1)
    return out


def to_car_bytes(wheel: int, speed: int) -> tuple[int, int]:
    """Map wheel%/speed% to the car's UDP byte values (see naomital/my-car-control).
    steering 0x40..0xC0 (0x80 center); throttle 0x80 stop .. 0x8A+ forward (tune on the car)."""
    steering = int(0x40 + (0xC0 - 0x40) * wheel / 100)
    throttle = int(0x80 + (0x8A - 0x80) * speed / 100 * 1.5)   # x1.5 headroom; tune
    return max(0, min(255, steering)), max(0x80, min(255, throttle))
