"""Training: find better controller settings in the simulator (random search - simple and clear).

    python src/train.py                    # about 5 minutes; shows the result, changes nothing
    python src/train.py --save             # also writes better settings to config.json

1. Try random settings, and the ones we have now, on the TRAIN races of benchmark.py.
   Bad settings are dropped after the first race.
2. The best three and the current ones drive the TEST races. Training never saw these, and they
   are driven at the training speed and at the careful first-run speed.
3. New settings are recommended only if they clearly beat the current ones there: more safe
   races, or at least 5% more points.

Measure the car first (hw_check.py, calibrate.py) and then train again: settings that are good
for a wrong simulator can be bad for the real car.
"""
from __future__ import annotations

import argparse
import csv
import random
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from benchmark import SECONDS, TEST, TRAIN, run_one, score, workers
from config import load, set_value

SEARCH = {                                       # what we search, and where
    "lookahead": (0.22, 0.42),
    "gain": (0.7, 2.0),
    "smooth": (0.0, 0.6),
    "speed_min": (25, 60),
}
CAREFUL = 40                                     # % - speed of the first runs on the real track


def random_settings(rng: random.Random) -> dict:
    s = {k: round(rng.uniform(a, b), 2) for k, (a, b) in SEARCH.items()}
    s["speed_min"] = round(s["speed_min"])
    return s


def clearly_better(new: tuple, old: tuple) -> bool:
    return new[0] > old[0] or (new[0] == old[0] and new[1] > 1.05 * old[1])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tries", type=int, default=30)
    ap.add_argument("--max-speed", type=float, default=60, help="speed cap %% to train for")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--save", action="store_true", help="write better settings to config.json")
    ap.add_argument("--out-dir", default="output")
    args = ap.parse_args()
    rng, ctl = random.Random(args.seed), load()["controller"]
    now = {k: ctl[k] for k in SEARCH}
    top = max(args.max_speed, ctl["speed_max"])
    tries = [now] + [random_settings(rng) for _ in range(args.tries)]
    t0 = time.monotonic()

    with ProcessPoolExecutor(workers()) as pool:
        def races(settings: list, scenarios, max_speed) -> list[list[dict]]:
            jobs = [(s, {**c, "speed_max": top}, max_speed, SECONDS) for c in settings for s in scenarios]
            done, n = list(pool.map(run_one, jobs)), len(scenarios)
            return [done[i * n:(i + 1) * n] for i in range(len(settings))]

        train = list(TRAIN.values())
        first = races(tries, train[:1], args.max_speed)
        good = [i for i, r in enumerate(first) if i == 0 or r[0]["safe"]]
        print(f"{len(good)} of {len(tries)} settings pass the first race ({time.monotonic() - t0:.0f} s)", flush=True)
        rest = races([tries[i] for i in good], train[1:], args.max_speed)
        results = {i: score(first[i] + r) for i, r in zip(good, rest)}
        best = sorted((i for i in results if i), key=results.get, reverse=True)[:3]
        final = [0] + best
        print(f"The best {len(best)} and the current settings drive the {len(TEST)} test races ...", flush=True)
        test = list(TEST.values())
        fast = races([tries[i] for i in final], test, args.max_speed)
        slow = races([tries[i] for i in final], test, min(CAREFUL, args.max_speed))
    checked = {i: score(a + b) for i, a, b in zip(final, fast, slow)}

    out = Path(args.out_dir) / time.strftime("train_%Y%m%d_%H%M%S.csv")
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="") as f:
        log = csv.writer(f)
        log.writerow([*SEARCH, "train_safe", "train_points", "test_safe", "test_points"])
        for i, s in enumerate(tries):
            log.writerow([*s.values(), *results.get(i, ("failed", "")), *checked.get(i, ("", ""))])
    print(f"\n{'settings':58}{'train (of ' + str(len(TRAIN)) + ')':>16}{'test (of ' + str(2 * len(TEST)) + ')':>17}")
    for i in final:
        text = " ".join(f"{k}={v}" for k, v in tries[i].items()) + (" (now)" if i == 0 else "")
        print(f"{text:58}{results[i][0]:>5} {results[i][1]:6.1f} p{checked[i][0]:>7} {checked[i][1]:6.1f} p")
    print(f"All tries: {out}   ({time.monotonic() - t0:.0f} s)")
    winner = max(final, key=checked.get)
    if not clearly_better(checked[winner], checked[0]):
        print("Nothing clearly better was found. Keep the current settings.")
        return
    print("Better settings:")
    for k, v in tries[winner].items():
        if args.save:
            set_value(f"controller.{k}", str(v), "chosen")
        else:
            print(f"    python src/config.py set controller.{k} {v} chosen")


if __name__ == "__main__":
    main()
