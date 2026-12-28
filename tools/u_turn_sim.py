"""Closed loop check of tight right U-turns (the simulator's standard tracks have none this tight).

    .venv/bin/python tools/u_turn_sim.py          # delay 0.55 s and 0.32 s (FAST_VIDEO=1)
"""
import math
import sys
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))


def track(r, straight=70):
    """Two straights and two half circles of radius r (cm)."""
    half = [(150 - straight / 2 + straight * i / 4, 100 - r) for i in range(5)]
    half += [(150 + straight / 2 + r * math.sin(math.pi * k / 6), 100 - r * math.cos(math.pi * k / 6)) for k in range(1, 6)]
    return half + [(300 - x, 200 - y) for x, y in half]


def one(job):
    import cv2
    import simulator
    r, delay, off = job
    cv2.setNumThreads(1)
    simulator.TRACKS["u"] = track(r)
    simulator.SIM["delay_frames"] = delay
    return simulator.race(40, "u", seed=1, max_speed=50, start_off_cm=off, stop_off_track=False)


if __name__ == "__main__":
    jobs = [(r, d, o) for d in (14, 8) for r in (12.5, 14, 18) for o in (0, 2)]
    with Pool(6, maxtasksperchild=1) as pool:
        for (r, d, o), q in zip(jobs, pool.map(one, jobs, chunksize=1)):
            lap = f"{q['lap_times_s'][0]} s" if q["lap_times_s"] else "none"
            print(f"radius {r} cm, delay {d} frames, start {o} cm aside: first lap {lap}, "
                  f"{q['off_track_frames']} frames off the road, at most {q['max_off_center_cm']} cm from the line")
