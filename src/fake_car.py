"""A fake RC car: listens for the UDP control packets on this computer and prints them.

Use it to test drive_car.py when you don't have the car:
    python src/fake_car.py                      # terminal 1
    python src/drive_car.py --source videos/7.mp4 --car-ip 127.0.0.1    # terminal 2

It checks every packet (length, header, checksum) and shows the steering/throttle
as wheel%/speed%, so you can see exactly what the real car would receive.
"""
from __future__ import annotations

import argparse
import socket
import time

from car_link import BASE_PACKET, CAR, STOP, THROTTLE_STOP

CONTROL_PORT, THROTTLE_FULL = CAR["port"], CAR["throttle_full"]
STEERING_LEFT, STEERING_RIGHT = CAR["steering_left"], CAR["steering_right"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=CONTROL_PORT)
    ap.add_argument("--seconds", type=float, default=0, help="quit after N seconds (0 = never)")
    args = ap.parse_args()

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("127.0.0.1", args.port))
    sock.settimeout(1.0)
    print(f"Fake car listening on 127.0.0.1:{args.port} (Ctrl+C to quit)")
    t0, n, bad, last_print, last = time.time(), 0, 0, 0.0, None
    try:
        while not args.seconds or time.time() - t0 < args.seconds:
            try:
                p, _ = sock.recvfrom(64)
            except socket.timeout:
                if last is not None:
                    print("  ... no packets for 1 s - the real car would stop now")
                    last = None
                continue
            ok = (len(p) == 16 and p[:9] == BASE_PACKET[:9] and p[14] == p[9] ^ p[10] ^ p[11])
            if not ok:
                bad += 1
                continue
            n += 1
            last = (p[9], p[10])
            if time.time() - last_print >= 0.5 or last == STOP:
                wheel = (p[9] - STEERING_LEFT) / (STEERING_RIGHT - STEERING_LEFT) * 100
                speed = (p[10] - THROTTLE_STOP) / max(1, THROTTLE_FULL - THROTTLE_STOP) * 100
                state = "STOP" if last == STOP else "drive"
                print(f"t={time.time() - t0:6.2f}s  steering=0x{p[9]:02X} ({wheel:5.1f}%)  "
                      f"throttle=0x{p[10]:02X} ({speed:5.1f}%)  {state}")
                last_print = time.time()
    except KeyboardInterrupt:
        pass
    print(f"Received {n} good packets, {bad} bad packets.")


if __name__ == "__main__":
    main()
