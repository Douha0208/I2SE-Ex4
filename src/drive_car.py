"""Drive the real FPV RC car autonomously (no human in the loop).

    car camera --RTSP--> [lane.py: middle line -> wheel%/speed%] --UDP--> car

Based on the course starter code (github.com/naomital/my-car-control):
  video  : rtsp://172.16.11.1/live/ch00_1
  control: UDP 172.16.11.1:23458, 16-byte packet, byte 9 = steering, byte 10 = throttle,
           byte 14 = XOR checksum of bytes 9..11. 0x80 = center / stop.

Usage (computer connected to the car's WiFi):
    python src/drive_car.py --dry-run          # look only: no commands sent (do this first!)
    python src/drive_car.py --max-speed 30     # first real test: slow
    python src/drive_car.py                    # race: 60 s
Test without a car (fake camera + fake car on this computer):
    python src/fake_car.py &
    python src/drive_car.py --source videos/7.mp4 --car-ip 127.0.0.1

Safety:
  * Ctrl+C, or SPACE / Q in the window (--show), stops the car immediately.
  * No new camera frame for 0.5 s -> stop.  Program ends (any way) -> stop is sent 10 times.
  * Lift the car off the ground for the first test!

Every run is recorded in output/race_<time>/: original.mp4, overlay.mp4,
controls.csv (time,frame,wheel,speed - one row per camera frame).
"""
from __future__ import annotations

import argparse
import csv
import socket
import threading
import time
from pathlib import Path

import cv2

from lane import Controller, LaneDetector, draw_overlay

# ----------------------------------------------------------- car protocol --
CAR_IP = "172.16.11.1"
CONTROL_PORT = 23458
RTSP_URL = "rtsp://172.16.11.1/live/ch00_1"
BASE_PACKET = bytes.fromhex("ca47d500000000006680808000008099")
STEERING_BYTE, THROTTLE_BYTE, CHECKSUM_BYTE = 9, 10, 14
CENTER = 0x80
STEERING_LEFT, STEERING_RIGHT = 0x00, 0xFF      # wheel 0% .. 100% (full range, checked with test_wheels.py)
THROTTLE_STOP = 0x80
THROTTLE_FULL = 0x90                            # speed 100% (tune on the car; starter "W" = 0x8A)
HEARTBEAT_S = 0.05                              # resend 20x per second (car stops otherwise)


def build_packet(steering: int, throttle: int) -> bytes:
    p = bytearray(BASE_PACKET)
    p[STEERING_BYTE] = max(0, min(255, steering))
    p[THROTTLE_BYTE] = max(0, min(255, throttle))
    p[CHECKSUM_BYTE] = p[9] ^ p[10] ^ p[11]
    return bytes(p)


def to_car_bytes(wheel: float, speed: float, invert_steering: bool = False) -> tuple[int, int]:
    """wheel% (50 = straight) and speed% (0..100) -> the car's steering/throttle bytes."""
    if invert_steering:
        wheel = 100 - wheel
    steering = round(STEERING_LEFT + (STEERING_RIGHT - STEERING_LEFT) * wheel / 100)
    throttle = round(THROTTLE_STOP + (THROTTLE_FULL - THROTTLE_STOP) * max(0.0, speed) / 100)
    return steering, throttle


class CarLink:
    """Keeps sending the latest command to the car (heartbeat) from a background thread."""

    def __init__(self, ip: str, port: int, dry_run: bool) -> None:
        self.addr, self.dry_run = (ip, port), dry_run
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.cmd = (CENTER, THROTTLE_STOP)
        self.sent = 0
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def set(self, steering: int, throttle: int) -> None:
        self.cmd = (steering, throttle)

    def _send(self, steering: int, throttle: int) -> None:
        if not self.dry_run:
            self.sock.sendto(build_packet(steering, throttle), self.addr)
            self.sent += 1

    def _loop(self) -> None:
        while not self._stop.is_set():
            self._send(*self.cmd)
            time.sleep(HEARTBEAT_S)

    def stop_car(self) -> None:
        self._stop.set()
        self._thread.join(timeout=1)
        for _ in range(10):                      # make sure the car gets it
            self._send(CENTER, THROTTLE_STOP)
            time.sleep(0.05)


class Camera:
    """Reads frames in a background thread and keeps only the newest one (no lag build-up).
    For a video file it plays at the file's real speed, like a live camera."""

    def __init__(self, source: str) -> None:
        self.is_file = Path(source).exists()
        self.cap = cv2.VideoCapture(source)
        if not self.cap.isOpened():
            raise SystemExit(f"Cannot open the camera / video: {source}\n"
                             "Are you connected to the car's WiFi? Try the URL in VLC.")
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        self.fps = self.cap.get(cv2.CAP_PROP_FPS) or 25.0
        if not 5 <= self.fps <= 60:
            self.fps = 25.0
        self.frame, self.frame_id, self.t_frame = None, -1, 0.0
        self.ended = False
        self._lock = threading.Lock()
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self) -> None:
        t0 = time.time()
        n = 0
        while True:
            ok, f = self.cap.read()
            if not ok:
                self.ended = True
                return
            if self.is_file:                       # play the file in real time
                time.sleep(max(0.0, t0 + n / self.fps - time.time()))
            with self._lock:
                self.frame, self.frame_id, self.t_frame = f, n, time.time()
            n += 1

    def latest(self):
        with self._lock:
            return self.frame, self.frame_id, self.t_frame


def main() -> None:
    ap = argparse.ArgumentParser(description="Autonomous driving of the FPV RC car")
    ap.add_argument("--source", default=RTSP_URL, help="RTSP URL of the car, or a video file")
    ap.add_argument("--car-ip", default=CAR_IP)
    ap.add_argument("--port", type=int, default=CONTROL_PORT)
    ap.add_argument("--seconds", type=float, default=60, help="race length")
    ap.add_argument("--max-speed", type=float, default=100, help="cap speed%% (use 30 for the first test)")
    ap.add_argument("--invert-steering", action="store_true", help="if the car turns the wrong way")
    ap.add_argument("--dry-run", action="store_true", help="do not send any command to the car")
    ap.add_argument("--show", action="store_true", help="show a live window (SPACE/Q = stop)")
    ap.add_argument("--out-dir", default="output")
    args = ap.parse_args()

    cam = Camera(args.source)
    link = CarLink(args.car_ip, args.port, args.dry_run)
    det, ctrl = LaneDetector(), Controller()

    run_dir = Path(args.out_dir) / time.strftime("race_%Y%m%d_%H%M%S")
    run_dir.mkdir(parents=True, exist_ok=True)
    writers: dict = {}
    log_f = open(run_dir / "controls.csv", "w", newline="")
    log = csv.writer(log_f)
    log.writerow(["time", "frame", "wheel", "speed"])

    print(f"{'DRY RUN - no commands sent. ' if args.dry_run else ''}Driving for {args.seconds:.0f} s"
          f" (max speed {args.max_speed:.0f}%). Ctrl+C to stop. Recording to {run_dir}")
    t_start, last_id, frames, reason = time.time(), -1, 0, "time is up"
    try:
        while time.time() - t_start < args.seconds:
            frame, fid, t_frame = cam.latest()
            if frame is None or fid == last_id:
                if cam.ended:
                    reason = "video ended"
                    break
                if frame is not None and time.time() - t_frame > 0.5:
                    link.set(CENTER, THROTTLE_STOP)          # camera froze -> stop
                time.sleep(0.002)
                continue
            last_id = fid
            h, w = frame.shape[:2]
            lane = det.detect(frame)
            wheel, speed = ctrl.update(lane, w, h)
            speed = min(speed, args.max_speed)
            link.set(*to_car_bytes(wheel, speed, args.invert_steering))

            t = time.time() - t_start
            log.writerow([f"{t:.3f}", fid, wheel, speed])
            vis = draw_overlay(frame, lane, wheel, speed, ctrl.target)
            if not writers:
                four = cv2.VideoWriter_fourcc(*"mp4v")
                writers = {k: cv2.VideoWriter(str(run_dir / f"{k}.mp4"), four, cam.fps, (w, h))
                           for k in ("original", "overlay")}
            writers["original"].write(frame)
            writers["overlay"].write(vis)
            frames += 1
            if args.show:
                cv2.imshow("drive_car (SPACE/Q = stop)", vis)
                if cv2.waitKey(1) & 0xFF in (ord(" "), ord("q"), 27):
                    reason = "stopped by key"
                    break
    except KeyboardInterrupt:
        reason = "stopped by Ctrl+C"
    finally:
        link.stop_car()                                      # ALWAYS stop the car
        for wr in writers.values():
            wr.release()
        log_f.close()
        if args.show:
            cv2.destroyAllWindows()
    dur = time.time() - t_start
    print(f"Stopped ({reason}). {frames} frames in {dur:.1f} s ({frames / max(dur, 1e-6):.1f} fps), "
          f"{link.sent} packets sent.\n-> {run_dir}")


if __name__ == "__main__":
    main()
