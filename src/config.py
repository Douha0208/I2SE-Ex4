"""Reads config.json - the one place for every number we tune on the car or the track.

    python src/config.py                              # list all settings and which are still guesses
    python src/config.py ready                        # what must still be measured before the track
    python src/config.py set car.throttle_start 134   # change one value and mark it "measured"
    python src/config.py set controller.gain 1.2 chosen
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

# I2SE_CONFIG=config_general.json chooses another settings file (go.sh general); normally config.json
CONFIG_FILE = Path(__file__).resolve().parent.parent / os.environ.get("I2SE_CONFIG", "config.json")
SOURCES = ("measured", "estimated", "starter", "chosen")


def read_entries(path: Path = CONFIG_FILE) -> dict:
    """The raw file: {section: {name: {value, source, note}}}, checked for mistakes."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    data.pop("_help", None)
    for section, entries in data.items():
        for name, e in entries.items():
            if "value" not in e or e.get("source") not in SOURCES:
                raise ValueError(f"config.json: {section}.{name} needs a value and a source from {SOURCES}")
    check(values(data))
    return data


def values(entries: dict) -> dict:
    return {s: {n: e["value"] for n, e in group.items()} for s, group in entries.items()}


def check(c: dict) -> None:
    """Refuse values that would be dangerous or make no sense."""
    car, safe, ctl = c["car"], c["safety"], c["controller"]
    rules = [
        (0 <= car["steering_left"] < car["steering_center"] < car["steering_right"] <= 255,
         "steering bytes must be left < center < right, inside 0..255 (use invert_steering to swap sides)"),
        (128 <= car["throttle_start"] <= car["throttle_full"] <= 255,
         "throttle must be 128 <= throttle_start <= throttle_full <= 255 (below 128 is reverse)"),
        (0 <= car["speed_cap"] <= 100, "speed_cap must be 0..100"),
        (0 < safe["stale_s"] < safe["trip_s"] <= 2, "safety times must be 0 < stale_s < trip_s <= 2 seconds"),
        (0 <= ctl["speed_min"] <= ctl["speed_max"] <= 100, "speeds must be 0 <= speed_min <= speed_max <= 100"),
        (0.2 <= ctl["dash_step"] <= 5, "dash_step must be 0.2..5 camera heights"),
        (0.2 <= ctl["horizon"] <= 0.6 and 0.2 <= ctl["focal"] <= 2, "horizon must be 0.2..0.6, focal 0.2..2"),
        (ctl["track_style"] in ("white", "dark"), "track_style must be white or dark"),
        (0 <= ctl["smooth"] < 1 and 0 <= ctl["lost_brake"] < 1, "smooth and lost_brake must be 0 <= x < 1"),
        (1 <= ctl.get("expo", 1) <= 3, "expo must be 1..3"),
        (0 <= ctl.get("full_lock_deg", 0) <= 90, "full_lock_deg must be 0..90"),
    ]
    for ok, message in rules:
        if not ok:
            raise ValueError("config.json: " + message)


def load(path: Path = CONFIG_FILE) -> dict:
    """Just the values: load()["car"]["port"] -> 23458."""
    return values(read_entries(path))


# Without these the car can drive off or not move at all, so measure them before the first track test.
NEEDED_ON_TRACK = ("car.steering_center", "car.invert_steering", "car.throttle_start", "car.throttle_full",
                   "controller.horizon", "controller.focal")


def not_ready(path: Path = CONFIG_FILE) -> list[str]:
    entries = read_entries(path)
    return [n for n in NEEDED_ON_TRACK if entries[n.split(".")[0]][n.split(".")[1]]["source"] != "measured"]


def set_value(name: str, text: str, source: str = "measured", path: Path = CONFIG_FILE) -> None:
    """Change one value in config.json (the layout stays). Refuses values that make no sense."""
    section, key = name.split(".") if name.count(".") == 1 else ("", "")
    entries = read_entries(path)
    if key not in entries.get(section, {}):
        raise ValueError(f"unknown setting {name!r}; write it like car.throttle_start (list: python src/config.py)")
    if source not in SOURCES:
        raise ValueError(f"source must be one of {SOURCES}")
    old = entries[section][key]["value"]
    new = text if isinstance(old, str) else json.loads(text)
    if isinstance(old, str) != isinstance(new, str) or isinstance(old, bool) != isinstance(new, bool):
        raise ValueError(f"{name} is now {old!r}; {text!r} is another kind of value")
    entries[section][key]["value"] = new
    check(values(entries))
    before = path.read_text(encoding="utf-8")
    start = before.index(f'"{section}": {{')
    row = re.compile(rf'("{key}"\s*:\s*{{"value": )(.*?)(,\s*"source": ")\w+')
    path.write_text(before[:start] + row.sub(lambda m: m[1] + json.dumps(new) + m[3] + source, before[start:], count=1),
                    encoding="utf-8")
    print(f"{name}: {old} -> {new} ({source})")


def main(args: list[str]) -> None:
    if args[:1] == ["set"] and len(args) in (3, 4):
        set_value(*args[1:])
    elif args == ["ready"]:
        missing = not_ready()
        print("READY: the car settings needed on the track are measured." if not missing
              else "NOT READY for the track. Still to measure: " + ", ".join(missing))
    elif args:
        raise SystemExit(__doc__)
    else:
        all_entries = read_entries()
        for section_name, group in all_entries.items():
            print(f"\n[{section_name}]")
            for key, entry in group.items():
                print(f"  {key:16} {str(entry['value']):32} {entry['source']:10} {entry['note']}")
        unsure = [f"{s}.{n}" for s, g in all_entries.items() for n, e in g.items()
                  if e["source"] in ("estimated", "starter")]
        print(f"\n{len(unsure)} values are NOT measured on our car/track yet: {', '.join(unsure)}")


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except ValueError as e:
        raise SystemExit(f"Nothing changed: {e}")
