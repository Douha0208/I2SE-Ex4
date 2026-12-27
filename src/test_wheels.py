"""Manual wheel test for the real car - LIFT THE CAR OFF THE GROUND FIRST.

Type the keys right in the terminal (no window, no Enter needed):

    A / D   steer a bit more LEFT / RIGHT (each press = 0x10)
    C       steering back to straight (steering_center in config.json)
    W       motor a bit faster forward (each press = +2)
    S       motor STOP
    SPACE   stop everything (straight + motor stop)
    Q       quit (the car is always stopped at the end)

Everything is also written to output/wheel_test_<time>.txt.

    python src/test_wheels.py
    python src/test_wheels.py --car-ip 127.0.0.1     # with src/fake_car.py
"""
from __future__ import annotations

import argparse
import select
import socket
import sys
import termios
import time
import traceback
import tty
from pathlib import Path

from car_link import CAR, THROTTLE_STOP, CarLink

CAR_IP, CONTROL_PORT, CENTER = CAR["ip"], CAR["port"], CAR["steering_center"]

STEER_STEP, THROTTLE_STEP, THROTTLE_MAX = 0x10, 2, 0xA0
# same physical keys on a Hebrew keyboard layout
HEBREW_KEYS = {"ש": "a", "ג": "d", "ב": "c", "'": "w", "ד": "s", "/": "q"}

HELP = """
  A = left    D = right    C = straight
  W = faster  S = motor stop
  SPACE = stop all          Q = quit
"""


def read_key(timeout: float) -> str | None:
    ready, _, _ = select.select([sys.stdin], [], [], timeout)
    return sys.stdin.read(1) if ready else None


def main() -> None:
    ap = argparse.ArgumentParser(description="Manual lifted-car wheel test")
    ap.add_argument("--car-ip", default=CAR_IP)
    ap.add_argument("--port", type=int, default=CONTROL_PORT)
    ap.add_argument("--out-dir", default="output")
    args = ap.parse_args()

    Path(args.out_dir).mkdir(parents=True, exist_ok=True)
    log_path = Path(args.out_dir) / time.strftime("wheel_test_%Y%m%d_%H%M%S.txt")
    log = open(log_path, "w")
    t0 = time.time()

    def say(msg: str) -> None:
        line = f"{time.time() - t0:7.2f}s  {msg}"
        print(line + "\r", flush=True)            # \r: terminal is in raw-ish mode
        log.write(line + "\n")
        log.flush()

    say(f"car {args.car_ip}:{args.port}")
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect((args.car_ip, args.port))
        say(f"network OK, my address towards the car: {s.getsockname()[0]}")
        s.close()
    except OSError as e:
        say(f"NETWORK ERROR (connected to the car WiFi?): {e}")

    steering, throttle = CENTER, THROTTLE_STOP
    link = CarLink(args.car_ip, args.port, dry_run=False)
    old = termios.tcgetattr(sys.stdin)
    print(HELP.replace("\n", "\r\n"), flush=True)
    try:
        tty.setcbreak(sys.stdin.fileno())
        while True:
            link.set(steering, throttle, frame_age=0.0)      # keep the watchdog fed: old commands stop the car
            if link.tripped():
                say(link.tripped())
                break
            ch = read_key(0.1)
            if ch is None:
                continue
            ch = HEBREW_KEYS.get(ch, ch.lower())
            if ch == "a":
                steering = max(0x00, steering - STEER_STEP)
            elif ch == "d":
                steering = min(0xFF, steering + STEER_STEP)
            elif ch == "c":
                steering = CENTER
            elif ch == "w":
                throttle = min(THROTTLE_MAX, throttle + THROTTLE_STEP)
            elif ch == "s":
                throttle = THROTTLE_STOP
            elif ch == " ":
                steering, throttle = CENTER, THROTTLE_STOP
            elif ch in ("q", "\x1b"):
                break
            else:
                say(f"key {ch!r} does nothing - use A D C W S SPACE Q (English keyboard!)")
                continue
            link.set(steering, throttle, frame_age=0.0)
            side = "STRAIGHT" if steering == CENTER else ("LEFT" if steering < CENTER else "RIGHT")
            say(f"key {ch.upper()!r}: steering=0x{steering:02X} ({side})  throttle=0x{throttle:02X}"
                f"  packets sent {link.sent}")
    except KeyboardInterrupt:
        say("Ctrl+C")
    except Exception:
        say("ERROR: " + traceback.format_exc())
    finally:
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old)
        link.stop_car()
        say(f"car stopped, {link.sent} packets sent")
        log.close()
        print(f"log: {log_path}")


if __name__ == "__main__":
    main()
