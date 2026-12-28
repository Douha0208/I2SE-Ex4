"""Benchmark: how well does the car drive with the settings in config.json?

    python src/benchmark.py                   # simulator, with speed_cap like the real car
    python src/benchmark.py --max-speed 60

The simulator is only as good as its numbers, so every race is also driven with a car that is
worse than we think: more delay, weaker steering, faster motor, a bad start. (Our real videos are
the other half of the benchmark: evaluate_lane.py for the detection, review_run.py for real runs.)

A race is SAFE when the car stays on the road and never uses more than 85% of the free room beside
it. Settings are compared by: 1. number of safe races, 2. points = meters driven x part of the room
that stayed free (fast is good, but a car that only just stays on the road will fail in reality).
"""
from __future__ import annotations

import argparse
import os
from concurrent.futures import ProcessPoolExecutor

from config import load, read_entries

SECONDS = 25                                     # enough for about one lap
SAFE_PART = 0.85
# name: (track, reverse, changes of the simulator, start this far beside the line in cm)
TRAIN = {
    "s_loop": ("s_loop", False, {}, 0),
    "s_loop back": ("s_loop", True, {}, 0),
    "s_loop +80 ms delay": ("s_loop", False, {"delay_frames": +2}, 0),
    "oval, 20% faster car": ("oval", False, {"max_speed_cms": 1.2}, 0),
}
TEST = {                                         # never used by train.py to choose
    "test_loop": ("test_loop", False, {}, 0),
    "test_loop back": ("test_loop", True, {}, 0),
    "test_loop +80 ms delay": ("test_loop", False, {"delay_frames": +2}, 0),
    "test_loop weak steering": ("test_loop", True, {"turn_r_left_cm": 1.15, "turn_r_right_cm": 1.15}, 0),
    "s_loop back, bad start": ("s_loop", True, {"delay_frames": +1}, 2.0),
    "oval back, slow motor": ("oval", True, {"motor_s": 1.5}, 0),
}


def run_one(job) -> dict:
    """One race. job = (scenario, controller settings to try, max speed, seconds)."""
    (track, reverse, changes, start), settings, max_speed, seconds = job
    import cv2                                   # imported here: every process needs its own copy
    import simulator
    from lane import CFG
    cv2.setNumThreads(1)
    keep, keep_cfg = dict(simulator.SIM), dict(CFG)
    try:
        for name, change in changes.items():     # delay, steer_bias: added; the others: a factor
            simulator.SIM[name] = simulator.SIM.get(name, 0) + change if name in ("delay_frames", "steer_bias") else simulator.SIM[name] * change
        CFG.update(settings)
        r = simulator.race(seconds, track, seed=1, reverse=reverse, max_speed=max_speed, start_off_cm=start)
    finally:
        simulator.SIM.clear()
        simulator.SIM.update(keep)
        CFG.clear()
        CFG.update(keep_cfg)
    r["used"] = r["max_off_center_cm"] / max(r["room_cm"], 0.1)
    r["safe"] = r["off_track_frames"] == 0 and r["used"] <= SAFE_PART
    return r


def score(results: list[dict]) -> tuple[int, float]:
    """(safe races, mean points). A race that is not safe gets 0 points."""
    points = [r["meters"] * (1 - r["used"]) * r["safe"] for r in results]
    return sum(r["safe"] for r in results), round(sum(points) / len(points), 2)


def workers() -> int:
    return max(1, min(6, (os.cpu_count() or 2) - 2))


def report(scenarios: dict, results: list[dict]) -> None:
    print(f"{'race':28}{'result':10}{'meters':>7}{'first lap':>11}{'room used':>11}")
    for name, r in zip(scenarios, results):
        word = "safe" if r["safe"] else "OFF ROAD" if r["off_track_frames"] else "too close"
        lap = f"{r['lap_times_s'][0]} s" if r["lap_times_s"] else "-"
        print(f"{name:28}{word:10}{r['meters']:7.1f}{lap:>11}{r['used']:>10.0%}")
    safe, points = score(results)
    print(f"{'TOTAL':28}{safe}/{len(results)} safe, {points:.1f} points")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-speed", type=float, default=load()["car"]["speed_cap"], help="default: speed_cap in config.json")
    ap.add_argument("--seconds", type=float, default=SECONDS)
    args = ap.parse_args()
    scenarios = TRAIN | TEST
    print(f"Speed cap {args.max_speed:g}%, {args.seconds:g} s per race. This takes about a minute.")
    with ProcessPoolExecutor(workers()) as pool:
        report(scenarios, list(pool.map(run_one, [(s, {}, args.max_speed, args.seconds) for s in scenarios.values()])))
    guesses = [n for n, e in read_entries()["simulator"].items() if e["source"] == "estimated"]
    if guesses:
        print("NOTE: the simulator still uses guesses for: " + ", ".join(guesses))


if __name__ == "__main__":
    main()
