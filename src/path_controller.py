"""General controller for tracks we do not know (config_general.json, controller.path_mode = true).

It knows nothing about a track: no shape, no order of turns, no times. In every picture:
1. Put the dashes on the floor (cm). Remember them while the car moves, so a dash that leaves the picture still counts.
2. Move the car forward by the commands that are still in the air (the delay): that is where the new command acts.
3. Steer to a point of the line a short way ahead. The steering is computed from the car's measured turning circles.
4. Drive as fast as the curvature ahead allows: brake before a bend, speed up after it.
5. A bend tighter than the car's circle: go through it from the outer side of the lane.
The pink-track Controller in lane.py is not used and not changed.
"""
from __future__ import annotations

import math

import numpy as np

from lane import CFG, Controller, LaneResult, to_floor

DEFAULTS = {
    "p_delay": 9, "p_look_cm": 9.0, "p_look_s": 0.15, "p_smooth_cm": 7, "p_max": 45.0, "p_min": 20.0, "p_full": 1.0,
    "p_brake": 1.6, "p_accel": 40.0, "p_out_cm": 2.0, "p_out_from": 0.9, "p_gain": 1.0, "p_trim": 0.05, "p_motor_s": 0.3,
    "p_blind_s": 5.0,
}


def move(pts: np.ndarray, x: float, z: float, th: float) -> np.ndarray:
    """Floor points as seen after the car drove to (x, z) and turned by th (right = +)."""
    c, s = math.cos(th), math.sin(th)
    d = pts - (x, z)
    return np.stack([d[:, 0] * c - d[:, 1] * s, d[:, 0] * s + d[:, 1] * c], 1)


class PathController:
    def __init__(self) -> None:
        self.p = {k: CFG.get(k, v) for k, v in DEFAULTS.items()}
        self.wheel, self.speed, self.target, self.gave_up = 50.0, 0.0, None, False
        self.sent = [(50, 0)] * max(1, int(self.p["p_delay"]))     # commands the picture does not show yet
        self.v_pic = 0.0                                             # speed of the car in the picture (cm/s)
        self.path = np.zeros((0, 2))                                 # the line on the floor, cm, seen from the picture
        self.blind = 0                                               # frames without the line
        self.offset = 0.0                                            # cm to the outer side for a tight bend (right = +)
        self.trim = 0.0

    # ------------------------------------------------------------ how the car moves --
    def _drive(self, cmds, v: float) -> tuple[float, float, float, float]:
        x = z = th = 0.0
        dt = 1 / CFG["fps"]
        for wheel, speed in cmds:
            v += (speed / 100 * CFG["cms_at_100"] - v) * min(1.0, dt / self.p["p_motor_s"])
            u = (wheel - 50) / 50 - self.trim
            th += v * u / (CFG["turn_r_left_cm"] if u < 0 else CFG["turn_r_right_cm"]) * dt
            x += v * math.sin(th) * dt
            z += v * math.cos(th) * dt
        return x, z, th, v

    def update(self, lane: LaneResult, width: int, height: int, frames: int = 1) -> tuple[int, int]:
        for _ in range(max(1, frames)):                              # the line moves toward us while we drive
            x, z, th, self.v_pic = self._drive(self.sent[:1], self.v_pic)
            if len(self.path):
                self.path = move(self.path, x, z, th)
            self.sent = self.sent[1:] + [self.sent[-1]]
        wheel, speed = self._command(lane, width, height, max(1, frames))
        self.sent[-1] = (wheel, speed)
        return wheel, speed

    # --------------------------------------------------------------------- the line --
    def _see(self, lane: LaneResult, width: int, height: int) -> bool:
        """Join the dashes of this picture with the remembered part just before them."""
        if lane.age > 0 or not lane.ok or len(lane.center_pts) < 2:
            return False
        new = to_floor([p[0] for p in lane.center_pts], [p[1] for p in lane.center_pts], height, width) * CFG["step_cm"]
        new = self._no_kinks(new)
        if len(new) < 2:
            return False
        old = self.path
        if len(old) > 2 and self.blind < 10:                         # after a longer gap the memory is only a guess
            gap = np.hypot(*(old[:, None] - new[None]).transpose(2, 0, 1))
            if gap.min(0)[:3].min() > 5.0:   # not our line at all: another part of the track
                return False
            if np.argmin(gap[:, 0]) > np.argmin(gap[:, -1]):         # the row was read from its far end
                new = new[::-1]
                gap = gap[:, ::-1]
            way = new[1] - new[0]
            before = old[((old - new[0]) @ way < -2.0 * np.hypot(*way)) & (np.arange(len(old)) < np.argmin(gap[:, 0]) + 1)]
            before = before[np.hypot(before[:, 0], before[:, 1]) < 25]
            new = np.vstack([before, new])
        self.path = new
        return True

    @staticmethod
    def _no_kinks(pts: np.ndarray) -> np.ndarray:
        """Cut off dashes that make a sharp corner: pencil marks and pieces of a side line (27 Dec, white board).
        A real bend turns at most about 45 degrees from dash to dash."""
        while len(pts) > 2:
            d = np.diff(pts, axis=0)
            w = np.arctan2(d[:, 0], d[:, 1])
            turn = np.abs((np.diff(w) + math.pi) % (2 * math.pi) - math.pi)
            bad = np.flatnonzero(turn > math.radians(55))
            if not len(bad):
                break
            b = int(bad[0])
            pts = pts[b + 1:] if b + 1 <= len(pts) - (b + 2) else pts[:b + 2]     # keep the longer part
        return pts

    @staticmethod
    def _back(q: np.ndarray, way: np.ndarray, k: np.ndarray) -> tuple:
        """The first dash seen can be 10 cm ahead: continue the line back to the car, with the bend it starts with."""
        if q[0] @ (math.sin(way[0]), math.cos(way[0])) <= 0:
            return q, way, k
        bend, w, a, pts, ways = float(np.mean(k[:6])), way[0], q[0].copy(), [], []
        for _ in range(20):
            a = a - (math.sin(w), math.cos(w))
            w -= bend
            pts.append(a)
            ways.append(w)
            if a @ (math.sin(w), math.cos(w)) < -1:
                break
        return np.vstack([pts[::-1], q]), np.r_[ways[::-1], way], np.r_[np.full(len(pts), bend), k]

    @staticmethod
    def _even(path: np.ndarray, smooth: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """The line with one point per cm, smoothed: points, direction (rad, right = +), curvature (1/cm)."""
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(path, axis=0).T))]
        keep = np.r_[True, np.diff(s) > 1e-3]
        s, path = s[keep], path[keep]
        u = np.arange(0, s[-1] + 1e-6, 1.0)
        q = np.stack([np.interp(u, s, path[:, j]) for j in (0, 1)], 1)
        n = min(smooth, max(1, (len(q) - 1) // 2 * 2 - 1))
        if n >= 3 and len(q) > n:
            pad = n // 2
            wide = np.vstack([2 * q[0] - q[pad:0:-1], q, 2 * q[-1] - q[-2:-pad - 2:-1]])
            q = np.stack([np.convolve(wide[:, j], np.ones(n) / n, "valid") for j in (0, 1)], 1)
        if len(q) < 3:
            return q, np.zeros(len(q)), np.zeros(len(q))
        d = np.gradient(q, axis=0)
        way = np.unwrap(np.arctan2(d[:, 0], d[:, 1]))
        k = np.gradient(way)
        k = np.convolve(np.pad(k, 2, "edge"), np.ones(5) / 5, "valid")
        return q, way, k

    # ------------------------------------------------------------------- the command --
    def _command(self, lane, width: int, height: int, frames: int) -> tuple[int, int]:
        p = self.p
        seen = not self.gave_up and self._see(lane, width, height)
        self.blind = 0 if seen else self.blind + frames
        turning = abs(self.wheel - 50) > 15
        if self.blind > (p["p_blind_s"] * CFG["fps"] if turning else CFG["lost_frames"]) or len(self.path) < 2:
            if self.blind > CFG["lost_frames"]:
                self.gave_up = True                                  # stay stopped: a line found later may be another lane
            self.speed, self.target = 0.0, None
            self.wheel = 50 + (self.wheel - 50) * 0.8
            return round(self.wheel), 0
        x, z, th, v = self._drive(self.sent[:-1], self.v_pic)        # where the new command starts to act
        q, way, k = self._even(move(self.path, x, z, th), int(p["p_smooth_cm"]))
        if len(q) < 3:
            return round(self.wheel), round(self.speed)
        q, way, k = self._back(q, way, k)
        r_side = np.where(k < 0, CFG["turn_r_left_cm"], CFG["turn_r_right_cm"])
        need = np.abs(k) * r_side                                    # 1 = this bend needs full steering
        i = int(np.argmin(np.hypot(q[:, 0], q[:, 1])))
        ahead = slice(i, None)

        # tight bend (ahead or here): use the outer side of the lane
        near = slice(max(0, i - 4), i + 28)
        j = max(0, i - 4) + int(np.argmax(need[near]))
        share = max(0.0, min(1.0, (need[j] - p["p_out_from"]) / 0.5))
        goal = -math.copysign(p["p_out_cm"] * share, k[j])
        self.offset += max(-0.12, min(0.12, goal - self.offset)) * frames
        line = q + self.offset * np.stack([np.cos(way), -np.sin(way)], 1)

        # steering: circle through the car and a point 'look' ahead on the line
        look = p["p_look_cm"] + p["p_look_s"] * v
        dist = np.hypot(line[:, 0], line[:, 1])
        far = np.flatnonzero((np.arange(len(line)) > i) & (dist >= look))
        if len(far):
            a = line[far[0]]
        else:                                                        # the line ends before: go on with its last bend
            left, w, a, bend = look - dist[-1], way[-1], line[-1].copy(), float(np.mean(k[-6:]))
            while left > 0:
                w += bend
                a += (math.sin(w), math.cos(w))
                left -= 1
        curve = 2 * a[0] / max(1e-6, a[0] ** 2 + a[1] ** 2)
        steer = p["p_gain"] * curve * (CFG["turn_r_left_cm"] if curve < 0 else CFG["turn_r_right_cm"])
        side = float(line[i] @ (math.cos(way[i]), -math.sin(way[i])))   # line is this far to the right (cm)
        if seen and need[max(0, i - 4):i + 15].max() < 0.35 and abs(side) < 3 and v > 3:
            self.trim = max(-0.25, min(0.25, self.trim + p["p_trim"] * side / 3 / CFG["fps"] * frames))
        steer = max(-1.0, min(1.0, steer + self.trim))
        self.wheel = 50 + 50 * steer

        # speed: what every point ahead allows, plus the way we have for braking
        allowed = p["p_max"] - (p["p_max"] - p["p_min"]) * np.minimum(1.0, need[ahead] / p["p_full"])
        way_cm = np.maximum(0.0, np.arange(len(allowed)) - 2.0)
        want = float(np.min(allowed + p["p_brake"] * way_cm))
        want = min(want, p["p_min"] + p["p_brake"] * len(allowed))   # we do not know what comes after the last dash
        hard = max(abs(steer - self.trim) - 0.3, abs(side) / 3 - 0.5, 0.0)   # steering a lot or beside the line: slower
        want = min(want, p["p_max"] - (p["p_max"] - p["p_min"]) * min(1.0, hard / 0.6))
        if not seen:
            want = p["p_min"]
        start = max(self.speed, p["p_min"])
        self.speed = max(p["p_min"], min(want, start + p["p_accel"] / CFG["fps"] * frames))
        # for the picture only: the steering point, as seen by the camera
        c, s_ = math.cos(-th), math.sin(-th)
        px, pz = a[0] * c - a[1] * s_ + x, a[0] * s_ + a[1] * c + z
        if pz > 1:
            below = CFG["focal"] * width / (pz / CFG["step_cm"] * CFG["dash_step"])
            self.target = (int(max(0, min(width - 1, width / 2 + px / pz * CFG["focal"] * width))),
                           int(min(height - 1, CFG["horizon"] * height + below)))
        return round(self.wheel), round(self.speed)


def make_controller(speed_cap: float = 100):
    """The controller the settings ask for. Without path_mode: the pink-track Controller, as always."""
    if not CFG.get("path_mode"):
        return Controller()
    ctrl = PathController()
    ctrl.p["p_max"] = min(ctrl.p["p_max"], speed_cap)            # so it knows the real speed of the car
    ctrl.p["p_min"] = min(ctrl.p["p_min"], speed_cap)
    return ctrl
