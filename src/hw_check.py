"""Guided checks and measurements on the real car. No track is needed.

    python src/hw_check.py camera      # picture size, frame rate, horizon and lens (nothing moves)
    python src/hw_check.py steering    # WHEELS IN THE AIR: left / center / right
    python src/hw_check.py stops       # WHEELS IN THE AIR: does every kind of stop work?
    python src/hw_check.py throttle    # on the floor, 1 m free: when does the car start to move?
    python src/hw_check.py delay       # on the floor, 1 m free: command -> seen by the camera
    python src/hw_check.py pulse --speed 40 --seconds 1            # drive a bit, then measure by hand
    python src/hw_check.py pulse --speed 40 --seconds 4 --wheel 0  # turning circle, full left

SPACE or Q in the small window (click it first) or Ctrl+C stops the car. Every movement goes
through the same watchdog as the race program (car_link.py). The program tells you which
values to put in config.json; it never changes them by itself.
Without a car: start src/fake_car.py and add --car-ip 127.0.0.1
"""
from __future__ import annotations

import argparse
import multiprocessing as mp
import os
import statistics
import sys
import time
from pathlib import Path

import cv2
import numpy as np

from car_link import CAR, THROTTLE_STOP, CarLink, to_car_bytes
from drive_car import Camera

WINDOW = "SPACE = STOP"
MAX_SPEED = 60                                   # % - no test may be faster
CONFIG_COMMAND = r".\go" if os.name == "nt" else "./go.sh"
MAX_THROTTLE = 150                               # the throttle test gives up here


class Stopped(Exception):
    pass


def say(text: str) -> None:
    print(text, flush=True)
    img = np.zeros((160, 640, 3), np.uint8)
    cv2.putText(img, text[:44], (15, 65), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (0, 255, 255), 2)
    cv2.putText(img, "click here, then SPACE = STOP", (15, 125), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (80, 80, 255), 2)
    cv2.imshow(WINDOW, img)
    cv2.waitKey(1)


# the same physical keys on a Hebrew keyboard layout
HEBREW_KEYS = {"צ": "m", "/": "q", "ש": "a", "ג": "d", "ד": "s"}


def terminal_key() -> int:
    """A key typed in the terminal (works even when the small window is not clicked)."""
    if os.name == "nt" or not sys.stdin.isatty():
        return 255
    import select
    if not select.select([sys.stdin], [], [], 0)[0]:
        return 255
    ch = sys.stdin.read(1)
    ch = HEBREW_KEYS.get(ch, ch.lower())
    return ord(ch) if len(ch) == 1 and ord(ch) < 256 else 255


def key() -> int:
    k = cv2.waitKey(5) & 0xFF
    if k == 255:
        k = terminal_key()
    if k in (ord(" "), ord("q"), 27):
        raise Stopped("stopped by key")
    return k


def ask(question: str) -> str:
    return input(question + " ").strip().lower()


def move(args, steps, until_key: str = ""):
    """steps = [(text, steering byte, throttle byte, seconds)]. ALWAYS ends with STOP.
    until_key: return the number of the step in which this key was pressed."""
    link = CarLink(args.car_ip, args.port, dry_run=False)
    old_tty = None
    if os.name != "nt" and sys.stdin.isatty():           # keys typed in the terminal, no Enter
        import termios, tty
        old_tty = termios.tcgetattr(sys.stdin)
        tty.setcbreak(sys.stdin.fileno())
    try:
        for i, (text, steering, throttle, seconds) in enumerate(steps):
            say(text)
            end = time.monotonic() + seconds
            while time.monotonic() < end:
                link.set(steering, throttle, frame_age=0.0)
                if link.tripped():
                    raise Stopped(link.tripped())
                k = key()                                   # SPACE / Q raise Stopped
                if until_key and k == ord(until_key):
                    return i
        return None
    finally:
        if old_tty is not None:
            import termios
            termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old_tty)
        if not link.stop_car():
            print("WARNING: no STOP packet could be sent! Pick the car up / switch it off.")
        say("Stopped.")


# ------------------------------------------------------------------ camera --
def lens_from_clicks(size, horizon_y=None, left_x=None, right_x=None, width_cm=29.7, distance_cm=50.0) -> dict:
    """The two camera numbers of the detector, from points in the picture."""
    w, h = size
    out = {}
    if horizon_y is not None:
        out["controller.horizon"] = round(horizon_y / h, 3)
    if left_x is not None and right_x is not None and left_x != right_x:
        out["controller.focal"] = round(abs(right_x - left_x) / w * distance_cm / width_cm, 3)
    return out


def click(img, text: str):
    """The user clicks one point in the picture. S = skip."""
    k = min(1.0, 1200 / img.shape[1])
    view, got = cv2.resize(img, None, fx=k, fy=k), []
    cv2.putText(view, text + "   (S = skip)", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
    cv2.imshow("camera", view)
    cv2.setMouseCallback("camera", lambda event, x, y, *_: event == cv2.EVENT_LBUTTONDOWN and got.append((x / k, y / k)))
    while not got:
        if cv2.waitKey(20) & 0xFF == ord("s"):
            return None
    return got[0]


def camera(args) -> dict:
    cam = Camera(args.source)
    cam.warm_up()
    t0, arrived, img = time.monotonic(), [], None
    while time.monotonic() - t0 < args.watch and not cam.ended:
        for _, t, img in cam.take_new():
            arrived.append(t)
        time.sleep(0.005)
    cam.close()
    if len(arrived) < 2:
        raise SystemExit("No frames arrived.")
    gaps = np.diff(arrived)
    print(f"Picture {img.shape[1]}x{img.shape[0]}, {len(gaps) / (arrived[-1] - arrived[0]):.1f} frames per second, "
          f"longest gap {gaps.max() * 1000:.0f} ms, {sum(gaps > 0.3)} gaps over 300 ms (each one would pause the car)")
    folder = Path(args.out_dir)
    folder.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(folder / "hw_camera.png"), img)
    print(f"Picture saved: {folder / 'hw_camera.png'}")
    if args.no_clicks:
        return {}
    mark = click(img, "Click the MARK at lens height")
    a, b = click(img, "Click the LEFT edge of the paper"), click(img, "Click the RIGHT edge of the paper")
    cv2.destroyAllWindows()
    found = lens_from_clicks((img.shape[1], img.shape[0]), mark and mark[1], a and a[0], b and b[0],
                             args.paper, args.distance)
    recommend(found)
    return found


def recommend(values: dict) -> None:
    if values:
        print("\nIf the result looks right, save it with:")
        for name, v in values.items():
            print(f"    {CONFIG_COMMAND} set {name} {str(v).lower()}")


# ------------------------------------------------------------- wheels in the air --
def steering(args) -> None:
    ask("Wheels IN THE AIR? Press Enter to start.")
    left, center, right = (to_car_bytes(w, 0, CAR["invert_steering"])[0] for w in (0, 50, 100))
    move(args, [("center", center, THROTTLE_STOP, 1.5), ("LEFT", left, THROTTLE_STOP, 2),
                ("center", center, THROTTLE_STOP, 1.5), ("RIGHT", right, THROTTLE_STOP, 2),
                ("center", center, THROTTLE_STOP, 1.5)])
    if ask("Did the wheels go LEFT first and then RIGHT? (y/n)") == "n":
        recommend({"car.invert_steering": not CAR["invert_steering"]})
        return
    recommend({"car.invert_steering": CAR["invert_steering"]})
    print("Straight ahead is checked on the floor: pulse --speed 40 --seconds 2")


def _crash(ip, port, steering_byte, throttle_byte) -> None:
    """A driving program that dies while the wheels turn (runs in its own process)."""
    link = CarLink(ip, port, dry_run=False)
    end = time.monotonic() + 2
    while time.monotonic() < end:
        link.set(steering_byte, throttle_byte, frame_age=0.0)
        time.sleep(0.02)
    os._exit(1)


def stops(args) -> dict:
    ask("Wheels IN THE AIR? Press Enter to start.")
    center, throttle = to_car_bytes(50, args.speed, False)
    results = {}

    def seen(name: str) -> None:
        results[name] = ask(f"  {name}: did the wheels turn and then stop within 1 second? (y/n)") == "y"

    print("1) normal stop after 2 s")
    move(args, [("driving, then normal stop", center, throttle, 2)])
    seen("normal stop")
    print("2) the program freezes after 2 s (no new commands)")
    link = CarLink(args.car_ip, args.port, dry_run=False)
    try:
        say("driving, then frozen")
        end = time.monotonic() + 2
        while time.monotonic() < end:
            link.set(center, throttle, frame_age=0.0)
            key()
        time.sleep(1.5)                          # say nothing: the watchdog must stop the car
        print(f"  watchdog: {link.tripped() or 'did NOT trip!'}")
    finally:
        link.stop_car()
    seen("frozen program")
    print("3) the program crashes after 2 s")
    p = mp.get_context("spawn").Process(target=_crash, args=(args.car_ip, args.port, center, throttle))
    p.start()
    p.join()
    time.sleep(1.5)
    seen("crashed program")
    print("4) SPACE: wait until the wheels turn, then press SPACE here in the Ubuntu window")
    try:
        move(args, [("press SPACE while the wheels turn", center, throttle, 15)])
        print("  no key arrived - press SPACE in the Ubuntu window (not the small one)")
    except Stopped as e:
        print(f"  {e}")
    seen("SPACE key")
    print("5) WiFi lost: when the wheels turn, switch off the WiFi of this computer (not the car)")
    t0 = time.monotonic()
    try:
        move(args, [("switch the WiFi OFF now", center, throttle, 15)])
    except Stopped as e:
        print(f"  {e} after {time.monotonic() - t0:.1f} s")
    seen("WiFi lost (the car stops by itself)")
    print("\nResult:")
    for name, ok in results.items():
        print(f"  {'OK    ' if ok else 'FAILED'} {name}")
    if not results["WiFi lost (the car stops by itself)"]:
        print("The car does not stop alone when the WiFi is lost: always keep a hand next to it.")
    if not all(ok for name, ok in results.items() if "WiFi" not in name):
        print("STOP HERE: do not drive on the floor before this is solved.")
    return results


# ---------------------------------------------------------------- on the floor --
def throttle(args) -> int | None:
    print("The car stands on the floor with 1 m free in front. The throttle rises slowly.\n"
          "Click the small window and press M as soon as the car MOVES (it stops then).")
    ask("Press Enter to start.")
    center = CAR["steering_center"]
    values = list(range(THROTTLE_STOP + 1, MAX_THROTTLE + 1))
    i = move(args, [(f"throttle {v}  -  press M when it moves", center, v, 0.8) for v in values], until_key="m")
    if i is None:
        print("No M was pressed. Did the car move at all? Is the battery full?")
        return None
    print(f"It moved at throttle {values[i]}. Do this 3 times, with a full battery, and use the largest number.")
    recommend({"car.throttle_start": values[i], "car.throttle_full": max(CAR["throttle_full"], values[i] + 10)})
    return values[i]


def first_motion(times, images, t_command: float) -> float | None:
    """Seconds from the command until the picture changes clearly more than its own noise."""
    small = [cv2.GaussianBlur(cv2.resize(cv2.cvtColor(i, cv2.COLOR_BGR2GRAY), (160, 90)), (5, 5), 0) for i in images]
    change = [(t, float(cv2.absdiff(a, b).mean())) for t, a, b in zip(times[1:], small, small[1:])]
    quiet = [c for t, c in change if t < t_command]
    if len(quiet) < 5:
        return None
    limit = max(statistics.mean(quiet) + 6 * statistics.pstdev(quiet), 1.5 * max(quiet), 0.4)
    return next((t - t_command for (t, c), (_, after) in zip(change, change[1:])
                 if t > t_command and c > limit and after > limit), None)


def delay(args) -> float | None:
    print(f"The car stands on the floor, 1 m free in front, looking at things with many details\n"
          f"(boxes, books, text) - nobody moves! It makes {args.times} short jumps.")
    ask("Press Enter to start.")
    cam = Camera(args.source)
    link = CarLink(args.car_ip, args.port, dry_run=False)
    center, power = to_car_bytes(50, args.speed, False)
    found = []
    try:
        cam.warm_up()
        for n in range(args.times):
            say(f"jump {n + 1} of {args.times}")
            frames, t_command = [], time.monotonic() + 1.5
            cam.take_new()
            while (now := time.monotonic()) < t_command + 1.5:
                on = t_command <= now < t_command + args.seconds
                link.set(center, power if on else THROTTLE_STOP, frame_age=0.0)
                frames += cam.take_new()
                if link.tripped():
                    raise Stopped(link.tripped())
                key()
            d = first_motion([t for _, t, _ in frames], [f for _, _, f in frames], t_command)
            print(f"  {'no clear motion' if d is None else f'{d * 1000:.0f} ms'}")
            found += [d] if d is not None else []
    finally:
        link.stop_car()
        cam.close()
        say("Stopped.")
    if len(found) < 3:
        print("Not enough clear jumps. More details in the picture, or --speed 50?")
        return None
    mid = statistics.median(found)
    print(f"Delay: median {mid * 1000:.0f} ms, from {min(found) * 1000:.0f} to {max(found) * 1000:.0f} ms "
          "(WiFi + motor + camera together)")
    recommend({"simulator.delay_frames": max(0, round(mid * 25))})
    return mid


def pulse(args) -> None:
    print(f"The car drives {args.seconds} s with speed {args.speed}% and wheel {args.wheel}%. Mark where it starts.")
    ask("Is the way free? Press Enter to start.")
    move(args, [(f"speed {args.speed}%, wheel {args.wheel}%",
                 *to_car_bytes(args.wheel, args.speed, CAR["invert_steering"]), args.seconds)])
    print("Now measure: the distance from start to end, or the diameter of the circle (middle of the car).\n"
          "Write it down; src/calibrate.py will ask for it.")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    tests = {"camera": camera, "steering": steering, "stops": stops, "throttle": throttle, "delay": delay, "pulse": pulse}
    ap.add_argument("test", choices=list(tests))
    ap.add_argument("--source", default=CAR["video_url"])
    ap.add_argument("--car-ip", default=CAR["ip"])
    ap.add_argument("--port", type=int, default=CAR["port"])
    ap.add_argument("--speed", type=float, default=40, help=f"speed %% (at most {MAX_SPEED})")
    ap.add_argument("--wheel", type=float, default=50, help="wheel %% (0 = left, 50 = straight, 100 = right)")
    ap.add_argument("--seconds", type=float, default=0.4)
    ap.add_argument("--times", type=int, default=5, help="delay: number of jumps")
    ap.add_argument("--watch", type=float, default=10, help="camera: seconds")
    ap.add_argument("--paper", type=float, default=29.7, help="camera: width of the paper in cm (A4 = 29.7)")
    ap.add_argument("--distance", type=float, default=50, help="camera: lens to paper in cm")
    ap.add_argument("--no-clicks", action="store_true", help="camera: only the picture and the frame rate")
    ap.add_argument("--out-dir", default="output")
    args = ap.parse_args()
    args.speed, args.seconds = max(0, min(MAX_SPEED, args.speed)), max(0, min(10, args.seconds))
    try:
        tests[args.test](args)
    except (Stopped, KeyboardInterrupt) as e:
        print(f"Ended: {e or 'Ctrl+C'}")
        return 1
    finally:
        cv2.destroyAllWindows()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
