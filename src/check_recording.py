"""Checks that a recorded run is complete and that its videos and CSV match.

    python src/check_recording.py output/race_20261227_170000
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import cv2

MAX_DRIFT = 0.03                                 # video length vs. real time


def count_frames(path: Path) -> tuple[int, float]:
    """Really decode the video (the number in the file header can be wrong)."""
    cap = cv2.VideoCapture(str(path))
    n = 0
    while cap.read()[0]:
        n += 1
    return n, cap.get(cv2.CAP_PROP_FPS)


def check(run_dir: Path) -> tuple[list[str], dict]:
    """Return (problems, facts). No problems = a valid recording."""
    run_dir = Path(run_dir)
    with open(run_dir / "controls.csv", newline="") as f:
        rows = list(csv.DictReader(f))
    n_orig, fps = count_frames(run_dir / "original.mp4")
    n_over, _ = count_frames(run_dir / "overlay.mp4")
    if len(rows) < 2:
        return ["fewer than 2 frames were recorded"], {"rows": len(rows)}
    problems = []
    if not len(rows) == n_orig == n_over:
        problems.append(f"different lengths: CSV {len(rows)}, original {n_orig}, overlay {n_over}")
    times, ids = [float(r["time"]) for r in rows], [int(r["frame"]) for r in rows]
    if any(b < a for a, b in zip(times, times[1:])):
        problems.append("the time column goes backwards")
    missing = ids[-1] - ids[0] + 1 - len(ids)
    if missing or any(b <= a for a, b in zip(ids, ids[1:])):
        problems.append(f"{missing} camera frames are missing")
    if not all(0 <= float(r["wheel"]) <= 100 and 0 <= float(r["speed"]) <= 100 for r in rows):
        problems.append("wheel or speed outside 0..100")
    real, video = times[-1], (len(rows) - 1) / fps
    drift = (video - real) / real if real else 0.0
    if abs(drift) > MAX_DRIFT:
        problems.append(f"video length {video:.2f}s but real time {real:.2f}s ({drift:+.1%}); trust the CSV time")
    return problems, {"rows": len(rows), "original": n_orig, "overlay": n_over, "fps": round(fps, 2),
                      "real_s": round(real, 2), "video_s": round(video, 2), "drift": f"{drift:+.1%}",
                      "skipped_by_controller": sum(r["processed"] == "0" for r in rows)}


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    found, facts = check(Path(sys.argv[1]))
    print(facts)
    print("VALID: videos and CSV match" if not found else "PROBLEMS:\n  " + "\n  ".join(found))
    raise SystemExit(bool(found))
