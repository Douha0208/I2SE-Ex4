"""Turns tape-measure results into simulator settings.

    python src/calibrate.py        # asks; Enter = "not measured", then the old value stays

It only calculates from what you type in, shows the result, and asks before it saves.
How to measure: docs/WINDOWS_HARDWARE_TEST.md, part 5.
"""
from __future__ import annotations

import math

from config import load, set_value

QUESTIONS = [  # name, question
    ("cam_height", "Camera lens above the floor (cm)"),
    ("wheelbase", "Front axle to rear axle (cm)"),
    ("car_width", "Car width, outside of the wheels (cm)"),
    ("speed", "Straight pulses: which --speed did you use (%)"),
    ("t1", "  short pulse: seconds"), ("d1", "  short pulse: distance (cm)"),
    ("t2", "  long pulse: seconds"), ("d2", "  long pulse: distance (cm)"),
    ("left_circle", "Circle with --wheel 0: diameter (cm, middle of the car)"),
    ("right_circle", "Circle with --wheel 100: diameter (cm, middle of the car)"),
    ("road", "TRACK: between the two edge lines, middle to middle (cm)"),
    ("line", "TRACK: width of a line (cm)"),
    ("dash", "TRACK: length of one dash (cm)"), ("gap", "TRACK: gap between two dashes (cm)"),
]


def calculate(m: dict, old: dict) -> tuple[dict, list[str]]:
    """m = what was measured (missing names are fine). Returns ({setting: value}, notes)."""
    out, notes = {}, []

    def have(*names):
        return all(m.get(n) is not None for n in names)

    if any(v is not None and v <= 0 for v in m.values()):
        raise ValueError("all measurements must be larger than 0")
    for name, setting in (("cam_height", "cam_height_cm"), ("wheelbase", "wheelbase_cm"), ("car_width", "car_width_cm"),
                          ("line", "line_cm"), ("dash", "dash_cm"), ("gap", "gap_cm")):
        if have(name):
            out["simulator." + setting] = m[name]
    if have("road"):
        out["simulator.road_half_cm"] = round(m["road"] / 2, 2)
    if have("speed", "t1", "d1", "t2", "d2"):
        if m["t2"] <= m["t1"] or m["d2"] <= m["d1"]:
            raise ValueError("the long pulse must be longer than the short one, in seconds and in cm")
        # starting and rolling out are the same in both pulses, so the difference is pure driving
        v = (m["d2"] - m["d1"]) / (m["t2"] - m["t1"])
        out["simulator.max_speed_cms"] = round(v / m["speed"] * 100, 1)
        notes.append(f"speed {m['speed']:g}% = {v:.0f} cm/s; an 8 m lap would take about {800 / v:.0f} s")
        if v * 60 < 800:
            notes.append("TOO SLOW for one 8 m lap in 60 s at this speed: a higher speed will be needed")
    circles = [m[c] for c in ("left_circle", "right_circle") if have(c)]
    if circles:
        base = m.get("wheelbase") or old["simulator"]["wheelbase_cm"]
        radius = max(circles) / 2                         # the weaker side decides what the car can do
        out["simulator.max_steer_deg"] = round(math.degrees(math.atan(base / radius)), 1)
        notes.append(f"the car cannot drive bends sharper than radius {radius:.0f} cm")
        if len(circles) == 2 and max(circles) > 1.15 * min(circles):
            notes.append("left and right differ by more than 15%: adjust car.steering_center / steering_left / steering_right")
    if have("dash", "gap"):
        height = m.get("cam_height") or old["simulator"]["cam_height_cm"]
        out["controller.dash_step"] = round((m["dash"] + m["gap"]) / height, 3)
    return out, notes


def main() -> None:
    print("Type the measured number, or just Enter if you did not measure it.")
    measured = {}
    for name, question in QUESTIONS:
        text = input(f"{question}: ").strip().replace(",", ".")
        if text:
            measured[name] = float(text)
    values, notes = calculate(measured, load())
    if not values:
        print("Nothing measured, nothing changed.")
        return
    print("\nResult:")
    for name, v in values.items():
        section, key = name.split(".")
        print(f"  {name:28} {load()[section][key]} -> {v}")
    for n in notes:
        print("  * " + n)
    if input("Save in config.json as 'measured'? (y/n) ").strip().lower() == "y":
        for name, v in values.items():
            set_value(name, str(v))


if __name__ == "__main__":
    try:
        main()
    except ValueError as e:
        raise SystemExit(f"Nothing changed: {e}")
