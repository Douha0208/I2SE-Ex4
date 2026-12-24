"""Sends commands to the car over UDP, from a SEPARATE PROCESS with a watchdog.

    drive_car.py --(steering, throttle, frame age)--> [watchdog process] --UDP 20x/s--> car

Why a separate process: if the driving program freezes or crashes, this one is still alive
and stops the car. The rules (times are in config.json -> safety):
  * no new command, or the camera frame behind it is older than stale_s -> send STOP;
    drive on when fresh commands arrive again (a short hiccup).
  * the same for trip_s, or UDP errors for trip_s -> TRIPPED: STOP for good.
    It never starts moving again by itself; a person must restart the program.
  * the driving program disappears -> send STOP 10 times and quit.

Limit: if the WiFi itself is down no STOP can reach the car. Only the car can stop itself then.
"""
from __future__ import annotations

import multiprocessing as mp
import signal
import socket
import time

from config import load

CAR = load()["car"]
SAFETY = load()["safety"]

# ----------------------------------------------- car protocol (course starter code) --
BASE_PACKET = bytes.fromhex("ca47d500000000006680808000008099")
STEERING_BYTE, THROTTLE_BYTE, CHECKSUM_BYTE = 9, 10, 14
THROTTLE_STOP = 0x80
STOP = (CAR["steering_center"], THROTTLE_STOP)
HEARTBEAT_S = 0.05                              # send 20x per second
STOP_REPEATS = 10


def build_packet(steering: int, throttle: int) -> bytes:
    p = bytearray(BASE_PACKET)
    p[STEERING_BYTE] = max(0, min(255, steering))
    p[THROTTLE_BYTE] = max(0, min(255, throttle))
    p[CHECKSUM_BYTE] = p[9] ^ p[10] ^ p[11]
    return bytes(p)


def to_car_bytes(wheel: float, speed: float, invert_steering: bool = False, car: dict = CAR) -> tuple[int, int]:
    """wheel% (50 = straight) and speed% (0..100) -> the car's steering/throttle bytes."""
    wheel, speed = max(0.0, min(100.0, wheel)), max(0.0, min(100.0, speed))
    if invert_steering:
        wheel = 100 - wheel
    side = car["steering_left"] if wheel < 50 else car["steering_right"]
    steering = round(car["steering_center"] + (side - car["steering_center"]) * abs(wheel - 50) / 50)
    if speed <= 0:
        return steering, THROTTLE_STOP
    return steering, round(car["throttle_start"] + (car["throttle_full"] - car["throttle_start"]) * speed / 100)


class Watchdog:
    """Decides what may be sent right now. No sockets, no clocks inside -> easy to test."""

    def __init__(self, stale_s: float, trip_s: float) -> None:
        self.stale_s, self.trip_s = stale_s, trip_s
        self.cmd, self.t_cmd, self.t_frame = None, 0.0, 0.0
        self.fail_since: float | None = None
        self.tripped = ""                       # the reason, once we stop for good
        self.state = "waiting"

    def command(self, steering: int, throttle: int, frame_age: float, now: float) -> None:
        self.cmd, self.t_cmd, self.t_frame = (steering, throttle), now, now - frame_age

    def sent(self, ok: bool, now: float) -> None:
        if ok:
            self.fail_since = None
        elif self.fail_since is None:
            self.fail_since = now

    def output(self, now: float) -> tuple[int, int]:
        if self.cmd is None and self.fail_since is None:
            return STOP                         # nothing to drive yet
        ages = {}
        if self.cmd is not None:
            ages = {"no new commands (program frozen?)": now - self.t_cmd,
                    "camera frames too old": now - self.t_frame}
        if self.fail_since is not None:
            ages["cannot send to the car (WiFi?)"] = now - self.fail_since
        reason, age = max(ages.items(), key=lambda kv: kv[1])
        if age >= self.trip_s and not self.tripped:
            self.tripped = reason
        if self.tripped:
            self.state = "TRIPPED: " + self.tripped
        elif self.fail_since is not None or age >= self.stale_s:
            self.state = "paused: " + reason
        else:
            self.state = "driving"
            return self.cmd
        return STOP


def serve(conn, sock, addr, safety: dict = SAFETY) -> None:
    """The watchdog loop. conn = pipe to the driving program, sock = None for a dry run."""
    dog = Watchdog(safety["stale_s"], safety["trip_s"])
    count, reported, quitting = 0, "", False

    def send(cmd) -> bool:
        nonlocal count
        if sock is None:
            return True
        try:
            sock.sendto(build_packet(*cmd), addr)
        except OSError:
            return False
        count += 1
        return True

    next_send = time.monotonic()
    try:
        while not quitting:
            while conn.poll(max(0.0, next_send - time.monotonic())):
                msg = conn.recv()
                if msg is None:                 # normal end of the run
                    quitting = True
                    break
                dog.command(*msg, now=time.monotonic())
            if quitting:
                break
            now = time.monotonic()
            dog.sent(send(dog.output(now)), now)
            if dog.state != reported:
                reported = dog.state
                conn.send(("state", reported))
            next_send = max(next_send + HEARTBEAT_S, now)
    except (EOFError, OSError):
        pass                                    # the driving program is gone -> stop the car
    delivered = 0
    for _ in range(STOP_REPEATS):
        delivered += send(STOP)
        time.sleep(HEARTBEAT_S)
    try:
        conn.send(("done", delivered, count))
    except OSError:
        pass


def _process_main(conn, addr, dry_run: bool) -> None:
    signal.signal(signal.SIGINT, signal.SIG_IGN)     # Ctrl+C must not kill the watchdog
    sock = None if dry_run else socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    conn.send(("ready",))
    serve(conn, sock, addr)


class CarLink:
    """The driving program's side: start the watchdog process and give it commands."""

    def __init__(self, ip: str, port: int, dry_run: bool) -> None:
        self.addr, self.dry_run = (ip, port), dry_run
        self.state, self.sent, self.stopped_ok = "waiting", 0, None
        ctx = mp.get_context("spawn")                # same behavior on Windows, Mac and Linux
        self.conn, child = ctx.Pipe()
        self.process = ctx.Process(target=_process_main, args=(child, self.addr, dry_run), daemon=True)
        self.process.start()
        child.close()
        if not self.conn.poll(20) or self.conn.recv() != ("ready",):
            raise SystemExit("The car-link process did not start. Nothing was sent to the car.")

    def set(self, steering: int, throttle: int, frame_age: float) -> None:
        try:
            self.conn.send((steering, throttle, frame_age))
        except OSError:
            self.state = "TRIPPED: the car-link process died"

    def tripped(self) -> str:
        """Empty string while all is fine, otherwise the reason we stopped for good."""
        self._read_messages()
        if not self.state.startswith("TRIPPED") and not self.process.is_alive():
            self.state = "TRIPPED: the car-link process died"
        return self.state if self.state.startswith("TRIPPED") else ""

    def _read_messages(self) -> None:
        try:
            while self.conn.poll():
                msg = self.conn.recv()
                if msg[0] == "state":
                    self.state = msg[1]
                elif msg[0] == "done":
                    self.stopped_ok, self.sent = msg[1] > 0, msg[2]
        except (EOFError, OSError):
            pass

    def stop_car(self) -> bool:
        """Stop the car and end the link. False = no STOP packet could be sent. Never raises."""
        try:
            self.conn.send(None)
        except OSError:
            pass
        self.process.join(timeout=2)
        self._read_messages()
        if self.stopped_ok is None:                  # the process died -> send STOP ourselves
            self.stopped_ok = self._stop_directly()
        if self.process.is_alive():
            self.process.terminate()
        return self.stopped_ok

    def _stop_directly(self) -> bool:
        if self.dry_run:
            return True
        delivered = False
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            for _ in range(STOP_REPEATS):
                try:
                    sock.sendto(build_packet(*STOP), self.addr)
                    delivered = True
                except OSError:
                    pass
                time.sleep(HEARTBEAT_S)
        return delivered
