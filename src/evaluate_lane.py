"""Is the detected middle line the RIGHT line? Compares it with hand-made labels.

    python src/evaluate_lane.py --videos videos                      # tuning frames
    python src/evaluate_lane.py --videos videos --split validation   # final score only!

Every video is played from the start, like a real drive, and scored on the labelled frames
(tests/lane_labels.json). A labelled frame is
  correct  the steering target lies on the true line (within 25 px of 848) AND the wheel command
           it gives differs by at most 10% from the one the true line gives
  WRONG    the detector claims to see the line, but it is not correct -> the car follows a false line
  missed   the detector says "I do not see it" -> the car brakes (safe, but slow)
Frames without a lane: correct = nothing is detected, WRONG = something is.
Do not tune anything on the validation frames - then their score means nothing.
"""
from __future__ import annotations

import argparse
import json
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2

from lane import LaneDetector, aim

LABELS = Path(__file__).resolve().parent.parent / "tests" / "lane_labels.json"
W, H = 848, 478                 # the labels are in this image size
MAX_PX, MAX_WHEEL = 25, 10


def distance_to_line(p, line) -> float:
    best = math.dist(p, line[0])
    for a, b in zip(line, line[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        t = max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy + 1e-9)))
        best = min(best, math.dist(p, (a[0] + t * dx, a[1] + t * dy)))
    return best


def extended(line, by=100):
    """The label a bit longer at its far end: the detector may see farther than the person labelled."""
    (x0, y0), (x1, y1) = line[-2:]
    k = by / max(1.0, math.hypot(x1 - x0, y1 - y0))
    return [*line, (x1 + k * (x1 - x0), y1 + k * (y1 - y0))]


def judge(lane, truth) -> str:
    if lane.age > 0 or not lane.ok:
        return "missed" if truth else "correct"
    if not truth:
        return "WRONG"
    (target, steer), (_, true_steer) = aim(lane.center_pts, W, H), aim(truth, W, H)
    good = distance_to_line(target, extended(truth)) <= MAX_PX and abs(steer - true_steer) * 50 <= MAX_WHEEL
    return "correct" if good else "WRONG"


def score_video(path: Path, style: str, frames: dict) -> dict:
    """{frame number: verdict} for the labelled frames of one video."""
    cap, det, out = cv2.VideoCapture(str(path)), LaneDetector(style), {}
    if not cap.isOpened():
        raise SystemExit(f"Cannot open {path}")
    for i in range(max(map(int, frames)) + 1):
        ok, frame = cap.read()
        if not ok:
            break
        lane = det.detect(cv2.resize(frame, (W, H), interpolation=cv2.INTER_AREA))
        if str(i) in frames:
            out[i] = judge(lane, frames[str(i)])
    return out


def jobs(split: str) -> list:
    todo = []
    for name, v in json.loads(LABELS.read_text(encoding="utf-8"))["videos"].items():
        if v["track"] == "none":            # the room without a track must stay empty in both styles
            frames = {f: p for f, p in v["frames"].items() if (int(f) < 750) == (split == "tuning")}
            todo += [(name, style, frames) for style in ("white", "dark")]
        elif v["split"] == split:
            todo.append((name, v["track"], v["frames"]))
    return todo


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--videos", default="videos")
    ap.add_argument("--split", choices=("tuning", "validation"), default="tuning")
    args = ap.parse_args()
    todo = jobs(args.split)
    with ProcessPoolExecutor(4) as pool:
        results = list(pool.map(score_video, *zip(*[(Path(args.videos) / n, s, f) for n, s, f in todo])))
    total = {}
    print(f"{args.split} frames\n{'video':24}{'style':8}{'correct':>8}{'WRONG':>7}{'missed':>8}")
    for (name, style, frames), got in zip(todo, results):
        n = {k: list(got.values()).count(k) for k in ("correct", "WRONG", "missed")}
        group = f"{style} track" if any(frames.values()) else "no track"
        for k in n:
            total.setdefault(group, dict.fromkeys(n, 0))[k] += n[k]
        bad = " ".join(f"{f}:{v}" for f, v in got.items() if v != "correct")
        print(f"{name:24}{style:8}{n['correct']:8}{n['WRONG']:7}{n['missed']:8}   {bad}")
    for group, n in total.items():
        print(f"{'TOTAL ' + group:32}{n['correct']:8}{n['WRONG']:7}{n['missed']:8}   "
              f"{n['correct'] / sum(n.values()):.0%} correct")


if __name__ == "__main__":
    main()
