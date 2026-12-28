"""After a real run: is the recording complete, how did it go, and the list of all runs.

    python src/review_run.py --laps 1 --off 0 --note "too wide in the second bend"    # the newest run
    python src/review_run.py output/race_20261228_100000 --laps 0 --off 1
    python src/review_run.py --list

Laps and "off" (how often a wheel left the lane) are what YOU saw; the program cannot know them.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from check_recording import check


def longest(flags) -> int:
    best = run = 0
    for f in flags:
        run = run + 1 if f else 0
        best = max(best, run)
    return best


def numbers(run_dir: Path) -> dict:
    """Facts from controls.csv."""
    with open(Path(run_dir) / "controls.csv", newline="") as f:
        rows = [r for r in csv.DictReader(f)]
    used = [r for r in rows if r["processed"] == "1"]
    if len(used) < 2:
        raise SystemExit("This run has no driving in it.")
    wheel, speed = [float(r["wheel"]) for r in used], [float(r["speed"]) for r in used]
    return {"seconds": round(float(rows[-1]["time"]), 1),
            "line_seen_percent": round(100 * sum(r["line"] == "seen" for r in used) / len(used), 1),
            "longest_unseen_frames": longest(r["line"] != "seen" for r in used),
            "mean_speed": round(sum(speed) / len(speed)),
            "full_steering_percent": round(100 * sum(w <= 5 or w >= 95 for w in wheel) / len(wheel), 1),
            "wheel_zigzag": round(sum(abs(b - a) for a, b in zip(wheel, wheel[1:])) / (len(wheel) - 1), 1)}


def hints(r: dict) -> list[str]:
    out = []
    if r["longest_unseen_frames"] > 10:
        out.append("The line was lost and the car stopped: look at that moment in overlay.mp4 (light? horizon? bend too sharp?)")
    if r["wheel_zigzag"] > 5:
        out.append("The steering is nervous: lower controller.gain a little, or raise controller.smooth")
    if r["full_steering_percent"] > 25:
        out.append("Full steering very often: drive slower in bends (controller.speed_min) or check the turning circle")
    return out


def save_result(run: Path, laps, off, note: str = "", lap_times=()) -> tuple[dict, list[str]]:
    """Check the recording and write result.json next to it."""
    problems, _ = check(run)
    r = {**numbers(run), "laps": laps, "off": off, "note": note,
         "recording": "valid" if not problems else "; ".join(problems)}
    if lap_times:
        r["lap_times_s"] = list(lap_times)
    (Path(run) / "result.json").write_text(json.dumps(r, indent=2), encoding="utf-8")
    return r, problems


def table(folder: Path) -> None:
    print(f"{'run':24}{'laps':>5}{'off':>5}{'time s':>8}{'speed':>7}{'seen':>8}  note")
    for f in sorted(folder.glob("race_*/result.json")):
        r = json.loads(f.read_text(encoding="utf-8"))
        print(f"{f.parent.name:24}{r['laps']!s:>5}{r['off']!s:>5}{r['seconds']:>8}{r['mean_speed']:>6}%{r['line_seen_percent']:>7}%  {r['note']}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run", nargs="?", help="default: the newest run")
    ap.add_argument("--laps", type=float)
    ap.add_argument("--off", type=int, help="how often a wheel left the lane")
    ap.add_argument("--note", default="")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--out-dir", default="output")
    args = ap.parse_args()
    if args.list:
        table(Path(args.out_dir))
        return 0
    runs = [Path(args.run)] if args.run else sorted(Path(args.out_dir).glob("race_*/"))[-1:]
    if not runs or not (runs[0] / "controls.csv").exists():
        raise SystemExit("No recorded run found.")
    run = runs[0]
    r, problems = save_result(run, args.laps, args.off, args.note)
    print(run)
    for k, v in r.items():
        print(f"  {k:22} {v}")
    for h in hints(r):
        print("  -> " + h)
    if args.laps is None or args.off is None:
        print("Please run it again with --laps and --off (what you saw).")
    return bool(problems)


if __name__ == "__main__":
    raise SystemExit(main())
