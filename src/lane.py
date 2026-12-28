"""Middle-line detection + simple steering/speed controller for an FPV RC car.

Two track styles (config.json -> controller -> track_style, or --style):
  white  white board, black solid edge lines, black dashed middle line
  dark   dark printed mat, white edge lines, white dashed middle line
Like the example in the assignment, the "middle line" we draw in yellow is the dashed line.

KISS pipeline (one frame in -> wheel% and speed% out):
  1. Mask: pixels that stand out from the mat right around them (dark on white / white on dark).
  2. Blobs: long blobs = edge lines. Small blobs that have mat on all sides = maybe dashes.
  3. Put the maybe-dashes on the FLOOR (flat floor, fixed camera -> simple perspective).
     There real dashes are easy to recognize: about the same size, the same distance apart,
     and each one points along the line. Shoes, hands and pieces of edge lines are not.
  4. Chain them from the car forward and give the chain points. The best chain is the middle
     line; if no chain is good enough we say "I do not see it" (the car brakes) - never a guess.
  5. Controller ("follow the carrot"): pick a point on the middle line a bit ahead of the car
     and turn the wheel toward it. The sharper the turn, the lower the speed.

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
    # where we look (fractions of the image height)
    "roi_top": 0.50,
    "roi_bottom": 0.98,
    # white track: mat = brighter than 60% of the bright level, line = darker than 55% of the mat around it
    "white_mat": 0.60, "white_line": 0.75,   # 0.55 missed motion-blurred dashes in pink-track bends
    # dark track: mat = darker than 70% of the bright level, line = brighter than the mat by 30% of it
    "dark_mat": 0.70, "dark_line": 0.30,
    "min_contrast": 25,     # (was 40, pink-track bends) and at least this many gray levels between line and mat
    # perspective: a pixel (x, y) is on the floor at X = (x - W/2) / (y - horizon),
    # Z = focal / (y - horizon) camera heights. horizon, focal and dash_step are in config.json.
    # All floor distances below are in "steps": 1 step = distance between neighbor dashes.
    "max_dist": 10.7,       # farther dashes are too small to trust
    "dash_len": (0.16, 2.7),
    "dash_max_width": 1.2,
    "edge_size": 0.16,      # a blob larger than this (x image width) that is not a dash = edge line
    "mat_around": 0.75,     # part of the ring around a dash that must be mat
    # the chain
    "step_ratio": (0.55, 1.7),  # allowed distance between neighbor dashes
    "axis_weight": 0.25,    # points lost when a dash points 45 deg away from the line (blur does that too)
    "extend": 2.0,          # steps the line may be continued past its last dash
    "max_turn_deg": 60,     # between two steps
    "max_dashes": 8,
    "max_blobs": 25,        # only the nearest ones (keeps it fast)
    "near_weight": 0.6,     # points lost per step between the car and the first dash
    "min_quality": 0.45,    # average points per step (0..1) to believe a chain
    "max_jump": 0.25,       # target moves more than this (x image width) in one frame = probably a wrong line
    "jump_frames": 3,       # ... unless it stays there this many frames
    "max_target_y": 0.92,   # a target lower than this (x image height) is not a real middle line
    "mat_min_sat": 0,       # > 0: the mat must be this colorful (0..255); config.json
    "full_lock_deg": 0,     # > 0: target this far aside (degrees) -> full lock; config.json
    # predictive steering (predict_steer); predict_frames = 0 switches it off. config.json
    "predict_frames": 0, "yaw_frames": 0, "yaw_gain": 1.0, "bend_slow_deg": 0.0, "accel_pct_s": 0.0, "crawl_duty": 1.0, "decel_pct_s": 0.0, "center_gain": 0.0, "exit_only_yaw": False, "trim_rate": 0.0, "right_scale": 1.0, "exit_accel": 0.0, "exit_slow": 0.4, "u_room": 1.0, "u_way_deg": 30.0, "u_wait_max": 1.0, "u_wait_frames_next": 0, "u_see_deg": 0.0, "u_wait_frames": 0, "u_duty": 0.0, "exit_accel_next": 0.0, "u_turn_deg_next": 0.0, "inside_cm": 0.0, "inside_gain": 0.25, "u_out_cm": 0.0, "u_far_cm": 0.0, "u_max_s": 10.0, "edge_lock": 0.0, "edge_lock_left": True, "edge_lock_min": 0.1, "edge_lock_to": 1.0, "crawl_duty_left": 0.0, "bend_ff": 0.0, "bend_ff_from": 40.0, "predict_gain": 1.0, "pursuit_cm": 12.0, "cms_at_100": 50.0,
    "step_cm": 0.0, "cam_height_cm": 4.0, "turn_r_left_cm": 20.0, "turn_r_right_cm": 12.0, "fps": 25.0,
    "expo": 1.0,            # steering curve: >1 = softer small corrections, same full lock (config.json)
    **load()["controller"],
}


@dataclass
class LaneResult:
    center_pts: list[tuple[int, int]]   # the middle line (dash centers), from the car forward
    edge_pts: list[tuple[int, int]]     # sample points on the solid edge lines (for display)
    ok: bool                            # seen now, or not longer than lost_frames ago
    age: int = 0                        # frames since we really saw it (0 = in this frame)


def line_mask(frame: np.ndarray, style: str) -> tuple[np.ndarray, np.ndarray]:
    """Two masks (255 = yes): line pixels, and mat pixels."""
    hgt = frame.shape[0]
    top, bottom = int(hgt * CFG["roi_top"]), int(hgt * CFG["roi_bottom"])
    roi = cv2.GaussianBlur(frame[top:bottom], (3, 3), 0)
    # "the mat right around" = the image without small things; done on a small copy (fast)
    small = (roi.shape[1] // 4, roi.shape[0] // 4)
    kernel = np.ones((17, 17), np.uint8)
    if style == "white":
        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        around = cv2.morphologyEx(cv2.resize(gray, small, interpolation=cv2.INTER_AREA), cv2.MORPH_CLOSE, kernel)
        around = cv2.resize(around, gray.shape[::-1])
        bright = np.percentile(gray, 90)
        is_mat = around > CFG["white_mat"] * bright
        if CFG["mat_min_sat"] > 0 and is_mat.any():  # colored mat (pink): grey carpet / floor is not mat
            sat = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)[..., 1]
            sat = cv2.morphologyEx(cv2.resize(sat, small, interpolation=cv2.INTER_AREA), cv2.MORPH_CLOSE, kernel)
            sat = cv2.resize(sat, gray.shape[::-1])
            if np.median(sat[is_mat]) > CFG["mat_min_sat"]:    # only when the mat we see IS colorful
                is_mat &= sat > CFG["mat_min_sat"]
        line = is_mat & (gray < CFG["white_line"] * around) & (cv2.subtract(around, gray) > CFG["min_contrast"])
        mat = is_mat & (gray > CFG["white_mat"] * bright)
    else:
        b, g, r = cv2.split(roi)
        low, high = cv2.min(cv2.min(b, g), r), cv2.max(cv2.max(b, g), r)      # colors have a small "low"
        around = cv2.morphologyEx(cv2.resize(low, small, interpolation=cv2.INTER_AREA), cv2.MORPH_OPEN, kernel)
        around = cv2.resize(around, low.shape[::-1])
        bright = np.percentile(low, 98)
        over = cv2.subtract(low, around)
        line = (over > CFG["dark_line"] * bright) & (over > CFG["min_contrast"])
        mat = high < CFG["dark_mat"] * bright
    out = []
    for m in (line, mat):
        full = np.zeros(frame.shape[:2], np.uint8)
        full[top:bottom][m] = 255
        out.append(full)
    return out[0], out[1]


def to_floor(xs, ys, hgt: int, wid: int) -> np.ndarray:
    """Pixels -> positions on the floor (X right, Z forward) in dash steps."""
    depth = np.maximum(np.asarray(ys, float) - CFG["horizon"] * hgt, 1.0) * CFG["dash_step"]
    return np.stack([(np.asarray(xs, float) - wid / 2) / depth, CFG["focal"] * wid / depth], -1)


@dataclass
class Dash:
    px: tuple[float, float]     # center in the image
    pos: np.ndarray             # center on the floor
    axis: np.ndarray            # direction it points to on the floor (unit vector)
    length: float
    width: float
    cut: bool                   # partly outside the picture: size and direction are unknown


def find_dashes(line: np.ndarray, mat: np.ndarray, max_wide: float = 0.25) -> tuple[list[Dash], np.ndarray]:
    """Return (blobs that can be dashes, mask of the edge lines).
    max_wide: a blob wider than this part of the picture is an edge line."""
    hgt, wid = line.shape
    n, labels, stats, cents = cv2.connectedComponentsWithStats(line, connectivity=8)
    dashes, edges = [], np.zeros_like(line)
    for i in range(1, n):
        x, y, w, h, area = stats[i]
        if area < 12:
            continue
        x0, y0, x1, y1 = max(0, x - 6), max(0, y - 4), min(wid, x + w + 6), min(hgt, y + h + 4)
        blob = (labels[y0:y1, x0:x1] == i).astype(np.uint8)
        ys, xs = np.nonzero(blob)
        floor = to_floor(xs + x0, ys + y0, hgt, wid)
        weight = 1 / np.maximum(ys + y0 - CFG["horizon"] * hgt, 1.0) ** 3        # far pixels cover more floor
        pos = (floor * weight[:, None]).sum(0) / weight.sum()
        d = floor - pos
        val, vec = np.linalg.eigh((d * weight[:, None]).T @ d / weight.sum())
        length, width = np.sqrt(12 * np.maximum(val[::-1], 1e-6))                # sides of an equal rectangle
        cut = x <= 1 or x + w >= wid - 1 or y + h >= int(hgt * CFG["roi_bottom"]) - 1
        size_ok = (cut or length >= CFG["dash_len"][0]) and length <= CFG["dash_len"][1] and width <= CFG["dash_max_width"]
        if not size_ok or w > max_wide * wid:
            if max(w, h) > CFG["edge_size"] * wid:
                edges[y0:y1, x0:x1][blob > 0] = 255
            continue
        ring = cv2.dilate(blob, np.ones((7, 9), np.uint8)) - cv2.dilate(blob, np.ones((3, 5), np.uint8))
        ring[max(0, int(hgt * CFG["roi_bottom"]) - y0):] = 0                     # below the ROI: unknown
        around = mat[y0:y1, x0:x1][ring > 0]
        if pos[1] <= CFG["max_dist"] and len(around) and (around > 0).mean() >= CFG["mat_around"]:
            dashes.append(Dash((float(cents[i][0]), float(cents[i][1])), pos, vec[:, 1], length, width, cut))
    return dashes, edges


def crosses(edges: np.ndarray, p, q) -> bool:
    """Is there an edge line between two image points?"""
    n = int(max(abs(p[0] - q[0]), abs(p[1] - q[1]))) + 1
    xs = np.linspace(p[0], q[0], n).astype(int).clip(0, edges.shape[1] - 1)
    ys = np.linspace(p[1], q[1], n).astype(int).clip(0, edges.shape[0] - 1)
    return bool(edges[ys, xs].any())


def step_points(a: Dash, b: Dash) -> float:
    """How well does dash b follow dash a? 1 = perfect, 0 = it does not."""
    d = b.pos - a.pos
    step = math.hypot(d[0], d[1])
    ratio, points = step, 1.0
    if ratio > CFG["step_ratio"][1] and not (a.cut or b.cut):    # maybe one dash between them is missing
        ratio, points = ratio / 2, 0.6
    if not CFG["step_ratio"][0] <= ratio <= CFG["step_ratio"][1]:
        return 0.0
    if step < 1.2 * (a.length + b.length) / 2:
        return 0.0                                    # no gap between them: pieces of one line
    points -= 0.5 * abs(math.log(ratio))
    if not (a.cut or b.cut):
        points -= 0.2 * abs(math.log(a.length / b.length))                   # same size?
    for dash in (a, b):                               # long dashes must point along the line
        if dash.length > 1.5 * dash.width and not dash.cut:
            along = min(1.0, abs(d[0] * dash.axis[0] + d[1] * dash.axis[1]) / step)
            points -= CFG["axis_weight"] * math.degrees(math.acos(along)) / 45
    return max(0.0, points)


def find_chain(dashes: list[Dash], edges: np.ndarray, last: list) -> list[Dash]:
    """The best row of dashes that starts near the car, or [] if none is good enough."""
    hgt, wid = edges.shape
    near = sorted(dashes, key=lambda p: math.hypot(*p.pos))[:CFG["max_blobs"]]
    follows = []                                      # for every dash: the 3 best next dashes
    for a in near:
        options = sorted(((step_points(a, b), k) for k, b in enumerate(near) if b is not a), reverse=True)
        options = [o for o in options[:6] if o[0] > 0]
        follows.append([o for o in options if not crosses(edges, a.px, near[o[1]].px)][:3])

    def longest(chain: list[int], total: float) -> tuple[float, list[int]]:
        """Try the possible next dashes; return the row with the most points."""
        best = (total, chain)
        if len(chain) >= CFG["max_dashes"]:
            return best
        for points, k in follows[chain[-1]]:
            if k in chain:
                continue
            if len(chain) > 1:                        # a road bends, but it has no corners
                a, b, c = near[chain[-2]].pos, near[chain[-1]].pos, near[k].pos
                turn = math.atan2(c[0] - b[0], c[1] - b[1]) - math.atan2(b[0] - a[0], b[1] - a[1])
                turn = abs(math.degrees((turn + math.pi) % (2 * math.pi) - math.pi))
                points -= 0.5 * turn / CFG["max_turn_deg"]
                if turn > CFG["max_turn_deg"] or points <= 0:
                    continue
            best = max(best, longest(chain + [k], total + points))
        return best

    best, best_score = [], -math.inf
    for i, start in enumerate(near[:6]):
        total, chain = longest([i], 0.0)
        old = bool(last) and min(math.dist(start.px, p) for p in last) < 0.08 * wid
        if len(chain) < (2 if old else 3) or total / (len(chain) - 1) < CFG["min_quality"]:
            continue
        # 3 good steps are enough proof; after that the row nearest to the car wins, not the longest
        score = min(total, 3.0) - CFG["near_weight"] * math.hypot(*start.pos) + 0.5 * old
        if crosses(edges, (wid / 2, hgt - 1), start.px):
            score -= 1.0                              # probably the road next to ours
        if score > best_score:
            best, best_score = [near[k] for k in chain], score
    return best


class LaneDetector:
    def __init__(self, style: str | None = None) -> None:
        self.style = style or CFG["track_style"]
        self.last_chain: list[tuple[int, int]] = []
        self.missing = 0

    def detect(self, frame: np.ndarray) -> LaneResult:
        # Big camera images (720p / 1080p) are shrunk first: faster, and the pixel sizes fit.
        scale = max(1.0, frame.shape[1] / CFG["process_width"])
        if scale > 1:
            frame = cv2.resize(frame, (CFG["process_width"], round(frame.shape[0] / scale)),
                               interpolation=cv2.INTER_AREA)
        masks = line_mask(frame, self.style)
        dashes, edges = find_dashes(*masks)
        fresh = self.missing <= CFG["lost_frames"]
        chain = find_chain(dashes, edges, self.last_chain if fresh else [])
        if not chain and CFG["wide_dash"] > 0:
            # In a U-turn the car stands across the road: a close dash then fills up to 1/3 of the picture
            # and was taken for an edge line, so the car stopped with the dashes in full view (26 Dec, 5 drives).
            # Second look, only when the normal one found nothing.
            dashes, edges = find_dashes(*masks, max_wide=CFG["wide_dash"])
            chain = find_chain(dashes, edges, self.last_chain if fresh else [])
        if chain:
            self.last_chain = [(int(d.px[0]), int(d.px[1])) for d in chain]
            self.missing = 0
        else:
            self.missing += 1
        ok = bool(self.last_chain) and self.missing <= CFG["lost_frames"]

        def full_size(pts):
            return pts if scale == 1 else [(int(x * scale), int(y * scale)) for x, y in pts]
        ys, xs = np.nonzero(edges)
        step = max(1, len(xs) // 150)
        edge_pts = [(int(x), int(y)) for x, y in zip(xs[::step], ys[::step])]
        return LaneResult(full_size(self.last_chain) if ok else [], full_size(edge_pts), ok, self.missing)


def aim(pts, width: int, height: int, yaw_deg: float = 0.0) -> tuple[tuple[int, int], float]:
    """The point on the middle line to drive to, and the steering for it (-1 = left .. 1 = right).

    We walk along the line (on the floor) as far as the "lookahead" row is away on a straight road.
    So in a bend the target stays at the same distance, no matter how many dashes we see."""
    car = (width / 2, height)                        # the car is at the bottom-center
    floor = to_floor([p[0] for p in pts], [p[1] for p in pts], height, width)
    left = float(to_floor(0, (1 - CFG["lookahead"]) * height, height, width)[1]) - math.hypot(*floor[0])
    target = pts[0]
    for p, q, a, b in zip(pts, pts[1:], floor, floor[1:]):
        step = math.hypot(*(b - a))
        if left <= 0:
            break
        t = min(1.0, left / max(step, 1e-6))         # point between two dashes (smooth)
        target = (int(p[0] + t * (q[0] - p[0])), int(p[1] + t * (q[1] - p[1])))
        left -= step
    if left > 0 and len(pts) > 1 and CFG["extend"]:  # the line ends too early: continue it a bit
        end = floor[-1] + (floor[-1] - floor[-2]) / max(step, 1e-6) * min(left, CFG["extend"])
        below = CFG["focal"] * width / (CFG["dash_step"] * max(end[1], 0.7))      # rows below the horizon
        target = (int(width / 2 + end[0] * CFG["dash_step"] * below), int(CFG["horizon"] * height + below))
    # yaw_deg: how far the car will still turn from the commands in the air (camera delay).
    # Seen from where the car will point, the target is that much less to the side.
    angle = math.degrees(math.atan2(target[0] - car[0], car[1] - target[1])) - yaw_deg
    x = max(-1.0, min(1.0, CFG["gain"] * angle / CFG["max_angle_deg"]))
    # expo > 1: small corrections on a straight get softer (less weaving with camera delay),
    # big ones in a bend get more through full_lock_deg
    soft = abs(x) ** CFG["expo"]
    # full_lock_deg > 0: a sharp bend (target this many degrees aside) still gets full lock,
    # even with a soft gain; it grows with the cube, so it hardly changes small corrections.
    bend = min(1.0, abs(angle) / CFG["full_lock_deg"]) ** 3 if CFG["full_lock_deg"] > 0 else 0.0
    return target, math.copysign(max(soft, bend), angle)


def line_bend(pts, width: int, height: int) -> float:
    """How much the dashed line turns from near the car to the far end, in degrees (+ = right)."""
    if len(pts) < 3:
        return 0.0
    f = to_floor([p[0] for p in pts], [p[1] for p in pts], height, width)
    near = math.atan2(f[1][0] - f[0][0], f[1][1] - f[0][1])
    far = math.atan2(f[-1][0] - f[-2][0], f[-1][1] - f[-2][1])
    return math.degrees((far - near + math.pi) % (2 * math.pi) - math.pi)


def line_across(pts, width: int, height: int) -> tuple[float, float]:
    """(direction of the near dashes in degrees, + = to the right; distance from the car to that line in cm)."""
    f = to_floor([p[0] for p in pts[:2]], [p[1] for p in pts[:2]], height, width) * CFG["step_cm"]
    way = math.atan2(f[1][0] - f[0][0], f[1][1] - f[0][1])
    return math.degrees(way), abs(f[0][0] * math.cos(way) - f[0][1] * math.sin(way))


def predict_steer(pts, width: int, height: int, sent) -> float | None:
    """Steering (-1..1) that knows about the delay. 'sent' = the last commands (wheel, speed), one per
    frame, oldest first; they are still "in the air" and will move the car before a new one counts.
    1. Put the dashes on the floor (cm, X right, Z forward).
    2. Drive the car forward with the commands in the air: where will it be when this command acts?
    3. From there: pure pursuit to the point of the middle line that is 'pursuit_cm' away.
    None = not enough line ahead of the predicted car."""
    cm = CFG["step_cm"] or CFG["dash_step"] * CFG["cam_height_cm"]   # 1 floor step (dash + gap) in cm
    floor = to_floor([p[0] for p in pts], [p[1] for p in pts], height, width) * cm
    x = z = th = 0.0
    dt = 1 / CFG["fps"]
    k_left, k_right = 1 / CFG["turn_r_left_cm"], 1 / CFG["turn_r_right_cm"]   # 1 / radius at full lock
    for wheel, speed in sent:
        v = speed / 100 * CFG["cms_at_100"]
        th += v * (wheel - 50) / 50 * (k_right if wheel > 50 else k_left) * dt
        x += v * math.sin(th) * dt
        z += v * math.cos(th) * dt
    c, s_ = math.cos(th), math.sin(th)
    rel = [((px - x) * c - (pz - z) * s_, (px - x) * s_ + (pz - z) * c) for px, pz in floor]
    look = CFG["pursuit_cm"]
    target = None
    for a, b in zip(rel, rel[1:]):                               # first crossing of the 'look' circle
        da, db = math.hypot(*a), math.hypot(*b)
        if b[1] > 0 and da <= look <= db:
            t = (look - da) / max(db - da, 1e-6)
            target = (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
            break
    if target is None:                                           # line shorter than 'look': its far end
        ahead = [p for p in rel if p[1] > 0.3 * look]
        if not ahead:
            return None
        target = ahead[-1]
    dist2 = target[0] ** 2 + target[1] ** 2
    curvature = 2 * target[0] / max(dist2, 1e-6)                 # circle through car and target
    steer = curvature / (k_right if curvature > 0 else k_left)  # share of full lock on that side
    return max(-1.0, min(1.0, CFG["predict_gain"] * steer))


class Controller:
    def __init__(self) -> None:
        self.wheel = 50.0
        self.speed = 0.0
        self.target: tuple[int, int] | None = None
        self.gave_up = False                         # lost too long: stay stopped until restart
        self.last_x: float | None = None             # last accepted target, x / image width
        self.jumps = 0
        self.crawl = 0.0
        self.bend_frames = 0                         # frames in a row of hard steering (a real bend)
        self.exit_cap: float | None = None           # speed cap that rises slowly after a bend (exit_accel)
        self.trim = 0.0                              # learned steering offset (the car's own pull)                             # for crawl_duty: drive / coast in a sharp bend
        self.turns: list[float] = []                 # wheel of the last frames with the line in view (hold_turn_s)
        self.u_seen = 0                              # frames with a U-turn ahead (u_turn_deg)
        self.u_left = 0                              # frames that we still count as "in the U-turn"
        self.u_across = 0                            # frames with the dashes lying across the road
        self.u_done = False                          # one U-turn is behind us (or running)
        self.u_in = False                            # already turning inside the U-turn
        self.u_rest = 0                              # frames until a new U-turn may begin (u_max_s after the last one)
        self.u_over = 0                              # frames in a row with straight dashes after full lock
        self.held = 0                                # frames in a row that we finish a turn without the line
        self.bad = 0                                 # frames in a row with a target at the very bottom
        self.sent: list = []                         # last commands (wheel, speed), for predict_steer

    def update(self, lane: LaneResult, width: int, height: int, frames: int = 1) -> tuple[int, int]:
        """frames = camera frames since the last call (more than 1 when frames were skipped):
        the last command was in force during the skipped ones, predict_steer must know that."""
        if self.sent and frames > 1:
            self.sent += [self.sent[-1]] * min(frames - 1, self._keep())
        wheel, speed = self._update(lane, width, height)
        self.sent = (self.sent + [(wheel, speed)])[-self._keep():]
        return wheel, speed

    @staticmethod
    def _keep() -> int:
        return max(CFG["predict_frames"], CFG["yaw_frames"], 1)

    def coming_yaw(self) -> float:
        """Degrees the car will still turn (right = +) from the last yaw_frames commands, which are
        still on their way (measured delay 0.55 s). Uses the measured turning circles."""
        dt, yaw = 1 / CFG["fps"], 0.0
        for wheel, speed in self.sent[-CFG["yaw_frames"]:] if CFG["yaw_frames"] > 0 else []:
            u = (wheel - 50) / 50
            yaw += speed / 100 * CFG["cms_at_100"] * u / (CFG["turn_r_left_cm"] if u < 0 else CFG["turn_r_right_cm"]) * dt
        return math.degrees(yaw) * CFG["yaw_gain"]

    def u_limit(self) -> float:
        """Bend (deg) that counts as a U-turn. The second U-turn is seen later, just after a left bend, and showed only
        80-100 deg (27 Dec: not recognised, over the inner line). The first bend of a race keeps the high limit."""
        return CFG["u_turn_deg_next"] if self.u_done and CFG["u_turn_deg_next"] > 0 else CFG["u_turn_deg"]

    def u_turn(self, lane: LaneResult, width: int, height: int, steer: float, bend: float) -> float:
        """Right U-turn: full lock as soon as the turning circle needs it. On 26 Dec the wheel fell to 34-58% while
        the dashes already ran across the road in front of the car; it crossed them and left the lane.
        Works only after a bend of more than u_turn_deg was seen ahead; normal bends keep their steering."""
        if CFG["u_turn_deg"] <= 0 or len(lane.center_pts) < 2:
            return steer
        self.u_left, self.u_rest = max(0, self.u_left - 1), max(0, self.u_rest - 1)
        self.u_seen = self.u_seen + 1 if bend > (CFG["u_see_deg"] or self.u_limit()) else 0
        if self.u_seen >= 5 and not self.u_rest:
            self.u_left = round(CFG["u_max_s"] * CFG["fps"])
        if not self.u_left:
            self.u_in, self.u_across, self.u_over = False, 0, 0
            return steer
        way, dist = line_across(lane.center_pts, width, height)
        self.u_over = self.u_over + 1 if self.u_in and abs(way) < 20 else 0
        if self.u_over >= CFG["fps"]:
            # The dashes run straight ahead for 1 s: the U-turn is over. Waiting for u_max_s kept these rules on in
            # the last corner; full lock there took the car over the inner line (race 135404, 27 Dec).
            # u_rest: the last corner bends up to 76 deg, near u_see_deg; it must not count as a new U-turn.
            self.u_rest, self.u_left, self.u_in = self.u_left, 0, False
            self.u_across = self.u_over = 0
            return steer
        still = min(120.0, max(90.0, way + bend))                         # degrees to turn until the U is done
        room = CFG["turn_r_right_cm"] * (1 - math.cos(math.radians(still)))  # sideways room that turn takes
        across = way > (30 if self.u_in else CFG["u_way_deg"]) and dist < room * CFG["u_room"]
        if across or self.u_across:
            self.u_across += 1
        if self.u_across > CFG["u_wait_frames_next" if self.u_done else "u_wait_frames"]:
            self.u_in = self.u_done = True
            across = way > 30 and dist < room * CFG["u_room"]
        if across and self.u_in:
            return 1.0
        if not self.u_in and way < 30:
            # The car's turning circle is wider than the U-turn: go in from the outer side of the lane. On 27 Dec
            # it went in on the dashes and drove over the inner line in both U-turns.
            return max(-1.0, steer - CFG["u_out_cm"] / 6)
        if not self.u_in:
            # Not at the turning point yet: the normal steering already gave full lock here for 1.4 s and took the
            # car back to the inner side (race 120807, 27 Dec).
            return min(steer, CFG["u_wait_max"])
        return steer

    def hold_turn(self) -> float | None:
        """The line left the picture in the middle of a real turn: go on turning, slowly, for hold_turn_s at
        most, until the line is seen again. None = no real turn, or long enough: brake and stop as usual."""
        t = self.turns
        if len(t) < 10 or self.held >= CFG["hold_turn_s"] * CFG["fps"]:
            return None
        side = 1 if t[-1] > 50 else -1
        if min(side * (w - 50) for w in t) < CFG["hold_turn_min"]:       # all the last 10 frames, same side
            return None
        self.held += 1
        return 50 + side * max(side * (w - 50) for w in t)

    def go_on_turning(self, turn: float) -> tuple[int, int]:
        self.wheel, self.target = turn, None
        self.speed = float(CFG["speed_min"])
        self.crawl += max(CFG["crawl_duty"], CFG["u_duty"] if self.u_in and turn > 97 else 0.0)
        if self.crawl < 1.0:
            return round(self.wheel), 0
        self.crawl -= 1.0
        return round(self.wheel), round(self.speed)

    def _update(self, lane: LaneResult, width: int, height: int) -> tuple[int, int]:
        if self.gave_up or lane.age > 0 or not lane.ok:
            if not self.gave_up and (turn := self.hold_turn()) is not None:
                return self.go_on_turning(turn)
            # We do not see the line NOW, so the last line is old news: brake from the first
            # missing frame and ease the wheel back to straight (holding a hard turn drove the
            # car off the mat on the pink track). Lost for longer than lost_frames -> full stop,
            # and stay stopped: a line found later is often another lane or an edge line.
            if not lane.ok:
                self.gave_up = True
            self.speed = 0.0 if self.gave_up else self.speed * CFG["lost_brake"]
            self.wheel = 50 + (self.wheel - 50) * 0.8
            self.target = None
            return round(self.wheel), round(self.speed)

        if self.u_left and len(lane.center_pts) > 1 and self.turns and self.turns[-1] > 65 \
                and line_across(lane.center_pts, width, height)[0] < -60:
            # In a right U-turn the dashes lie across the road and the row can be read from the wrong end:
            # the wheel jumped from 100 to 19% (race 182233). The road goes on to the right.
            lane.center_pts.reverse()
        if self.u_left and CFG["u_far_cm"] > 0 and lane.center_pts:
            # In the middle of a U-turn a line that begins far away is another part of the track: keep turning.
            near = to_floor([lane.center_pts[0][0]], [lane.center_pts[0][1]], height, width)[0] * CFG["step_cm"]
            if math.hypot(*near) > CFG["u_far_cm"] and (turn := self.hold_turn()) is not None:
                return self.go_on_turning(turn)
        yaw = self.coming_yaw()
        bend = line_bend(lane.center_pts, width, height)
        if CFG["exit_only_yaw"] and bend * yaw > 0:
            # Inside a long bend the line keeps turning as fast as the car: taking the whole coming
            # turn off made the car turn too little in the U-turn (26 Dec, wheel 85-94 instead of 100).
            yaw = math.copysign(max(0.0, abs(yaw) - abs(bend)), yaw)
        target, steer = aim(lane.center_pts, width, height, yaw)
        if CFG["center_gain"] > 0 and lane.center_pts:
            # Stay ON the dashes: aiming far ahead alone let the car run beside the line in long
            # bends (26 Dec). Add how far the nearest dash is beside the car (cm, + = right).
            near = to_floor([lane.center_pts[0][0]], [lane.center_pts[0][1]], height, width)[0]
            off_cm = near[0] * (CFG["step_cm"] or CFG["dash_step"] * CFG["cam_height_cm"])
            steer = max(-1.0, min(1.0, steer + CFG["center_gain"] * off_cm / 6.0))
            over = abs(off_cm) - CFG["inside_cm"]
            if CFG["inside_cm"] > 0 and over > 0 and off_cm * bend < 0 and self.u_done and not self.u_left:
                # Too far on the inner side of a bend (27 Dec: over the inner line in the last corner): go back out.
                steer = max(-1.0, min(1.0, steer + math.copysign(CFG["inside_gain"] * over, off_cm)))
            if CFG["trim_rate"] > 0 and abs(bend) < 15:
                # On straight road: learn the car's own pull. On 26 Dec the wheel stood at ~62% on
                # every straight and the car still ran left of the dashes; this slowly adds that.
                self.trim = max(-0.3, min(0.3, self.trim + CFG["trim_rate"] / CFG["fps"] * off_cm / 6.0))
            steer = max(-1.0, min(1.0, steer + self.trim))
        if target[1] > CFG["max_target_y"] * height:
            # The "line" lies along the bottom of the picture: we are on (or past) an edge line,
            # not following the middle line. Treat as not seen; for too long -> stop for good.
            if self.u_left and not self.gave_up and (turn := self.hold_turn()) is not None:
                return self.go_on_turning(turn)          # U-turn: the line across the road is just very near
            self.bad += 1
            if self.bad > CFG["lost_frames"]:
                self.gave_up = True
            self.speed = 0.0 if self.gave_up else self.speed * CFG["lost_brake"]
            self.wheel = 50 + (self.wheel - 50) * 0.8
            self.target = None
            return round(self.wheel), round(self.speed)
        self.bad = self.held = 0
        x = target[0] / width
        if self.last_x is not None and abs(x - self.last_x) > CFG["max_jump"] and self.jumps < CFG["jump_frames"]:
            # The target jumped across the picture in one frame. On the pink track this was a wrong
            # chain (a dash joined to an edge line) that turned the car full left. Ignore it for a
            # few frames: hold the wheel and brake a little. If it stays, it is real.
            self.jumps += 1
            self.speed *= CFG["lost_brake"]
            self.target = None
            return round(self.wheel), round(self.speed)
        self.jumps, self.last_x, self.target = 0, x, target
        if CFG["predict_frames"] > 0:                # steer for where the car WILL be (camera delay)
            p = predict_steer(lane.center_pts, width, height, self.sent[-CFG["predict_frames"]:])
            if p is not None:
                steer = p
        if steer < 0 and CFG["predict_frames"] <= 0:
            # The car turns left much less than right for the same command (circles 40 cm vs 24 cm,
            # measured 25 Dec). Give left turns more, so the same bend gets the same real turn.
            steer = max(-1.0, steer * CFG["turn_r_left_cm"] / CFG["turn_r_right_cm"])
        u_turn = CFG["u_turn_deg"] > 0 and (self.u_left > 0 or bend > self.u_limit())   # has its own rule: u_turn()
        if CFG["bend_ff"] > 0 and lane.center_pts and steer * bend > 0 and not u_turn:
            # Turn as much as the dashes bend: 26 Dec the U-turns got only 65-94% wheel and the car
            # ran wide off the line. A bend of 90 deg ahead adds bend_ff of full lock.
            extra = max(0.0, abs(bend) - CFG["bend_ff_from"]) / 45.0          # only sharp bends (U-turns)
            steer = max(-1.0, min(1.0, steer + math.copysign(CFG["bend_ff"] * extra, bend)))
        if steer > 0 and abs(bend) < 25:
            # The car turns right much more sharply than left: Doha saw it take too much wheel to
            # the right (26 Dec). Less wheel on gentle right turns only - U-turns still get full lock.
            steer *= CFG["right_scale"]
        # U-turn: the dashes run sideways and leave the picture at its edge (car faces across the track).
        # Aim-point steering then gives only 60-70%; the car goes wide and loses the line (26.12, top-left U).
        # edge_lock > 0: share of the width that counts as 'at the edge'.
        # Only boosts a turn already going that way (in an S-bend the far end is at the edge too).
        # Test: the far end of the seen line is at the picture edge and the line crosses at least half the width.
        if CFG["edge_lock"] > 0 and lane.center_pts and len(lane.center_pts) >= 3:
            near, far = lane.center_pts[0], lane.center_pts[-1]
            edge = CFG["edge_lock"] * width
            if steer > CFG["edge_lock_min"] and far[0] > width - edge and far[0] - near[0] > 0.5 * width:
                steer = max(steer, CFG["edge_lock_to"])
            elif CFG["edge_lock_left"] and steer < -CFG["edge_lock_min"] and far[0] < edge and near[0] - far[0] > 0.5 * width:
                steer = min(steer, -CFG["edge_lock_to"])
        steer = self.u_turn(lane, width, height, steer, bend)
        wheel = 50 + 50 * steer
        # Slow down for the bend we SEE coming (the dashes ahead turn), not only for the steering now,
        # and drop the speed at once; after the bend speed up again little by little (accel_pct_s).
        slow = abs(steer)
        if CFG["bend_slow_deg"] > 0:
            slow = max(slow, min(1.0, abs(line_bend(lane.center_pts, width, height)) / CFG["bend_slow_deg"]))
        speed = CFG["speed_max"] - (CFG["speed_max"] - CFG["speed_min"]) * slow
        k = CFG["smooth"]
        self.wheel = k * self.wheel + (1 - k) * wheel
        self.turns = (self.turns + [self.wheel])[-10:]
        if CFG["accel_pct_s"] > 0:
            start = max(self.speed, CFG["speed_min"])            # from standing: begin slowly
            down = start - CFG["decel_pct_s"] / CFG["fps"] if CFG["decel_pct_s"] > 0 else -1e9
            self.speed = max(min(speed, start + CFG["accel_pct_s"] / CFG["fps"]), min(start, down))
        else:
            self.speed = k * self.speed + (1 - k) * speed
        # Bend over (wheel nearly straight AND the dashes ahead straight): begin again at speed_min and speed
        # up only exit_accel % per second, so the car settles on the straight line first (Doha, 26 Dec).
        # Nothing changes before the end of the first bend.
        ease = 1.0
        if CFG["exit_accel"] > 0:
            if abs(steer) >= 0.5:
                self.bend_frames += 1
            elif self.bend_frames >= 10 and slow < CFG["exit_slow"]:
                self.bend_frames, self.exit_cap = 0, float(CFG["speed_min"])
            elif self.bend_frames < 10:
                self.bend_frames = 0
            if self.exit_cap is not None:
                self.speed = min(self.speed, self.exit_cap)
                ease = (self.exit_cap - CFG["speed_min"]) / max(1e-6, CFG["speed_max"] - CFG["speed_min"])
                self.exit_cap += (self.u_done and CFG["exit_accel_next"] or CFG["exit_accel"]) / CFG["fps"]
                if self.exit_cap >= CFG["speed_max"]:
                    self.exit_cap = None
        # The motor has almost no slow gear: 15% and 30% are nearly the same real speed. In a sharp
        # bend drive only part of the frames and coast in the others (crawl_duty 0.5 = half), so
        # the car really is slower there. Straight road: always drive.
        crawl = CFG["crawl_duty_left"] if steer < 0 and CFG["crawl_duty_left"] > 0 else CFG["crawl_duty"]
        duty = 1.0 - slow * (1.0 - crawl)            # left bends may drive more (crawl_duty_left)
        duty = min(duty, CFG["crawl_duty"] + (1.0 - CFG["crawl_duty"]) * ease)   # really slow after a bend too
        if self.u_in and steer >= 0.95:
            duty = max(duty, CFG["u_duty"])          # full lock drives the same circle at any speed: do not crawl here
        self.crawl += duty
        if self.crawl < 1.0:
            return round(self.wheel), 0
        self.crawl -= 1.0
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
