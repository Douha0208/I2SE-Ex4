"""Middle-line detection + simple steering/speed controller for an FPV RC car.

The course track is a WHITE mat with BLACK solid edge lines and a BLACK DASHED
middle line. Like the example in the assignment, the "middle line" we draw in
yellow is that dashed line, and the car follows it.

KISS pipeline (one frame in -> wheel% and speed% out):
  1. Mask the black line pixels that lie on the white mat.
  2. Split the mask into blobs. Small blobs = dashes, long blobs = edge lines.
  3. Chain the dashes from the car forward -> the middle line (yellow).
  4. Controller ("follow the carrot"): pick a point on the middle line a bit
     ahead of the car and turn the wheel toward it. The sharper the turn,
     the lower the speed.

Conventions (same as the assignment example):
  wheel 50% = straight, >50% = right, <50% = left (55% = a bit right).
  speed 0% = stop, 100% = max forward (no reverse).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import cv2
import numpy as np

from config import load

# ---------------------------------------------------------------- settings --
# Detection numbers are here (use --debug to see the mask). The controller numbers, which we
# tune on the car, are in config.json -> controller.
CFG = {
    # where the mat is in the image (fractions of the image height)
    "roi_top": 0.50,
    "roi_bottom": 0.98,
    "white_frac": 0.80,     # mat = brighter than 80% of the ROI's bright level
    "dark_frac": 0.50,      # line = darker than 50% of the bright level, inside the mat
    # what counts as a dash (fractions of the image width / pixels)
    "dash_min_area": 6,
    "dash_max_area": 2500,
    "dash_max_size": 0.13,  # a dash's bounding box is smaller than 13% of the width
    "max_step": 0.22,       # max jump between two dashes in the chain (x width)
    "max_turn_deg": 70,     # the chain may not bend more than this between dashes
    "max_dashes": 8,
    "merge_dist": 0.025,    # blobs closer than this (x width) are pieces of the same dash
    "n_starts": 4,          # how many start dashes to try (best first)
    "start_band": 0.12,     # start dashes must be within 12% of the image height of the lowest one
    **load()["controller"],
}


@dataclass
class LaneResult:
    center_pts: list[tuple[int, int]]   # the middle line (dash centers), from the car forward
    edge_pts: list[tuple[int, int]]     # sample points on the solid edge lines (for display)
    ok: bool                            # seen now, or not longer than lost_frames ago
    age: int = 0                        # frames since we really saw it (0 = in this frame)


def line_mask(frame: np.ndarray) -> np.ndarray:
    """Binary mask (255 = black line pixel lying ON the white mat)."""
    hgt = frame.shape[0]
    gray = cv2.GaussianBlur(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (5, 5), 0)
    roi = gray[int(hgt * CFG["roi_top"]):int(hgt * CFG["roi_bottom"])]
    bright = float(np.percentile(roi, 90))
    mat = (gray > CFG["white_frac"] * bright).astype(np.uint8)
    mat = cv2.morphologyEx(mat, cv2.MORPH_CLOSE, np.ones((31, 31), np.uint8))  # swallow the lines
    mat = cv2.erode(mat, np.ones((15, 15), np.uint8))                         # skip the mat border
    mask = ((gray < CFG["dark_frac"] * bright) & (mat > 0)).astype(np.uint8) * 255
    mask[: int(hgt * CFG["roi_top"])] = 0
    mask[int(hgt * CFG["roi_bottom"]):] = 0
    return mask


def find_blobs(mask: np.ndarray) -> tuple[list[tuple[float, float]], list[tuple[int, int]]]:
    """Return (dash centers, edge-line sample points)."""
    wid = mask.shape[1]
    n, labels, stats, cents = cv2.connectedComponentsWithStats(mask, connectivity=8)
    dashes, edges = [], []
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        if area < CFG["dash_min_area"]:
            continue
        if area <= CFG["dash_max_area"] and max(w, h) <= CFG["dash_max_size"] * wid:
            dashes.append((float(cents[i][0]), float(cents[i][1])))
        elif max(w, h) > CFG["dash_max_size"] * wid:
            ys, xs = np.nonzero(labels[y:y + h, x:x + w] == i)
            step = max(1, len(xs) // 25)
            edges += [(int(x + a), int(y + b)) for a, b in zip(xs[::step], ys[::step])]
    return dashes, edges


def merge_close(dashes, min_dist: float) -> list[tuple[float, float]]:
    """A dash that the mask split into 2 pieces -> one point (their average)."""
    out: list[list[float]] = []
    for x, y in sorted(dashes, key=lambda p: -p[1]):
        for m in out:
            if math.hypot(x - m[0] / m[2], y - m[1] / m[2]) < min_dist:
                m[0] += x; m[1] += y; m[2] += 1
                break
        else:
            out.append([x, y, 1])
    return [(m[0] / m[2], m[1] / m[2]) for m in out]


def chain_from(start, dashes, wid: int) -> list[tuple[float, float]]:
    """Follow the dashes forward (up the image) from one start dash."""
    left = [p for p in dashes if p != start]
    cur = start
    chain = [cur]
    direction = None
    while left and len(chain) < CFG["max_dashes"]:
        best, best_cost = None, None
        for p in left:
            dx, dy = p[0] - cur[0], p[1] - cur[1]
            dist = math.hypot(dx, dy)
            if dy > 2 or dist > CFG["max_step"] * wid:   # must go forward, not too far
                continue
            if direction is not None:
                cos = (dx * direction[0] + dy * direction[1]) / (dist + 1e-6)
                if cos < math.cos(math.radians(CFG["max_turn_deg"])):
                    continue
                cost = dist * (2 - cos)                   # prefer straight-ish continuations
            else:
                cost = dist
            if best_cost is None or cost < best_cost:
                best, best_cost = p, cost
        if best is None:
            break
        dist = math.hypot(best[0] - cur[0], best[1] - cur[1]) + 1e-6
        direction = ((best[0] - cur[0]) / dist, (best[1] - cur[1]) / dist)
        chain.append(best)
        left.remove(best)
        cur = best
    return chain


def chain_dashes(dashes, start_x: float, hgt: int, wid: int) -> list[tuple[float, float]]:
    """Link dashes into the middle line, starting near the car and going forward.

    We try a few possible start dashes, best first (low in the image = close to the car,
    and near last frame's line). The first one that continues into a row of at least
    3 dashes wins - a piece of an edge line or a shoe does not, the real dashed line does.
    If none reaches 3, we take the longest chain.
    """
    dashes = merge_close(dashes, CFG["merge_dist"] * wid)
    if not dashes:
        return []
    # a start must be near the car (low in the image) - never a far piece of track
    lowest = max(p[1] for p in dashes)
    near = [p for p in dashes if p[1] >= lowest - CFG["start_band"] * hgt]
    starts = sorted(near, key=lambda p: -(p[1] - 0.7 * abs(p[0] - start_x)))[:CFG["n_starts"]]
    best = []
    for s in starts:
        c = chain_from(s, dashes, wid)
        if len(c) >= 3:
            return c
        if len(c) > len(best):
            best = c
    return best


class LaneDetector:
    def __init__(self) -> None:
        self.last_chain: list[tuple[int, int]] = []
        self.missing = 0

    def detect(self, frame: np.ndarray) -> LaneResult:
        # Big camera images (720p / 1080p) are shrunk first: faster, and the pixel sizes in CFG fit.
        scale = max(1.0, frame.shape[1] / CFG["process_width"])
        if scale > 1:
            frame = cv2.resize(frame, (CFG["process_width"], round(frame.shape[0] / scale)),
                               interpolation=cv2.INTER_AREA)
        hgt, wid = frame.shape[:2]
        dashes, edges = find_blobs(line_mask(frame))
        start_x = self.last_chain[0][0] if self.last_chain else wid / 2
        chain = chain_dashes(dashes, start_x, hgt, wid)
        if len(chain) >= 2:
            self.last_chain = [(int(x), int(y)) for x, y in chain]
            self.missing = 0
        else:
            self.missing += 1
        ok = bool(self.last_chain) and self.missing <= CFG["lost_frames"]
        def full_size(pts):
            return pts if scale == 1 else [(int(x * scale), int(y * scale)) for x, y in pts]
        return LaneResult(full_size(self.last_chain) if ok else [], full_size(edges), ok, self.missing)


def aim(pts, width: int, height: int) -> tuple[tuple[int, int], float]:
    """The point on the middle line to drive to, and the steering for it (-1 = left .. 1 = right)."""
    car = (width / 2, height)                        # the car is at the bottom-center
    target = pts[-1]
    want = car[1] - CFG["lookahead"] * height        # the image row we want to look at
    for p, q in zip(pts, pts[1:]):                   # walk along the line until that row
        if q[1] <= want <= p[1] and p[1] != q[1]:
            t = (p[1] - want) / (p[1] - q[1])        # point between two dashes (smooth)
            target = (int(p[0] + t * (q[0] - p[0])), int(want))
            break
    angle = math.degrees(math.atan2(target[0] - car[0], car[1] - target[1]))
    return target, max(-1.0, min(1.0, CFG["gain"] * angle / CFG["max_angle_deg"]))


class Controller:
    def __init__(self) -> None:
        self.wheel = 50.0
        self.speed = 0.0
        self.target: tuple[int, int] | None = None

    def update(self, lane: LaneResult, width: int, height: int) -> tuple[int, int]:
        if lane.age > 0 or not lane.ok:
            # We do not see the line NOW, so the last line is old news: hold the wheel and brake
            # from the first missing frame; lost for longer than lost_frames -> full stop.
            self.speed = self.speed * CFG["lost_brake"] if lane.ok else 0.0
            self.target = None
            return round(self.wheel), round(self.speed)

        self.target, steer = aim(lane.center_pts, width, height)
        wheel = 50 + 50 * steer
        speed = CFG["speed_max"] - (CFG["speed_max"] - CFG["speed_min"]) * abs(steer)
        k = CFG["smooth"]
        self.wheel = k * self.wheel + (1 - k) * wheel
        self.speed = k * self.speed + (1 - k) * speed
        return round(self.wheel), round(self.speed)


def draw_overlay(frame: np.ndarray, lane: LaneResult, wheel: int, speed: int,
                 target: tuple[int, int] | None = None) -> np.ndarray:
    out = frame.copy()
    hgt, wid = out.shape[:2]
    for p in lane.edge_pts:
        cv2.circle(out, p, 2, (255, 120, 0), -1)                       # edge lines: blue dots
    if len(lane.center_pts) >= 2:                                      # middle line: yellow
        old = lane.age > 0                                             # (thin gray = an old line)
        cv2.polylines(out, [np.array(lane.center_pts, np.int32)], False,
                      (160, 160, 160) if old else (0, 255, 255), 2 if old else 6, cv2.LINE_AA)
    if target is not None:
        cv2.line(out, (wid // 2, hgt - 1), target, (0, 200, 0), 2, cv2.LINE_AA)
        cv2.circle(out, target, 7, (0, 200, 0), -1)                    # steering target
    color = (0, 0, 255) if not lane.ok else (0, 165, 255) if lane.age else (0, 255, 0)
    k = max(1.0, wid / CFG["process_width"])                           # bigger image -> bigger text
    def px(v):
        return round(v * k)
    cv2.rectangle(out, (0, 0), (wid, px(40)), (0, 0, 0), -1)
    cv2.putText(out, f"Wheel: {wheel}%   Speed: {speed}%", (px(10), px(28)),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8 * k, color, px(2), cv2.LINE_AA)
    bx, bw = wid - px(170), px(150)                                    # steering bar
    cv2.rectangle(out, (bx, px(12)), (bx + bw, px(28)), (255, 255, 255), px(1))
    cv2.line(out, (bx + bw // 2, px(8)), (bx + bw // 2, px(32)), (255, 255, 255), px(1))
    cv2.circle(out, (bx + int(bw * wheel / 100), px(20)), px(6), color, -1)
    return out
