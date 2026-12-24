"""The smartphone app: start, watch and STOP the car from a phone.

    python src/web_app.py            # then open the printed address on the phone

    phone browser <--WiFi--> web_app.py (this computer) --> drive_car.run_car() --> car_link.py --> car

The phone only presses Start and Stop: all driving is done by the same code as drive_car.py.
Safety:
  * STOP needs no PIN: everybody may stop the car. Start needs the PIN printed here.
  * If no phone has been heard for PHONE_LOST_S during a real run, the car stops: nobody could press
    STOP any more. (Phone locked, app closed, WiFi gone.)
  * The watchdog process of car_link.py works as always, also if this program crashes.
Modes: car = drive | look = camera and yellow line, nothing is sent | sim = simulator, needs no car.
Only Python's own web server is used: no extra package and no internet.
"""
from __future__ import annotations

import argparse
import json
import random
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import cv2

from car_link import CAR
from config import load, not_ready
from drive_car import run_car
from lane import CFG
from review_run import save_result
from simulator import SIM, TRACKS, race

PAGE = Path(__file__).with_name("web_page.html")
PHONE_LOST_S = 3.0
PICTURE_WIDTH = 480                              # small picture = little WiFi traffic, the car needs it more
MAX_SECONDS, MAX_SPEED = 120, 60
MODES = ("car", "look", "sim")


class App:
    """What is going on right now. One run at a time."""

    def __init__(self, source: str, car_ip: str, port: int, out_dir: str, pin: str) -> None:
        self.source, self.car_ip, self.port, self.out_dir, self.pin = source, car_ip, port, out_dir, pin
        self.lock = threading.Lock()
        self.thread: threading.Thread | None = None
        self.phone_seen = 0.0
        self.make_picture, self.frame = None, 0
        self.state, self.mode, self.message = "ready", "", ""
        self.wheel, self.speed, self.line = 50, 0, "-"
        self.t_drive: float | None = None        # when the first command was given
        self.t_end: float | None = None
        self.laps: list[float] = []              # seconds since the start, one for every lap
        self.last_run: Path | None = None        # waits for "how many laps / times off"
        self.stop_reason = ""

    # ------------------------------------------------------------ called by the phone --
    def start(self, mode: str, seconds: float, max_speed: float) -> str:
        """Returns an error text, or an empty string."""
        if mode not in MODES or not (1 <= seconds <= MAX_SECONDS and 0 <= max_speed <= MAX_SPEED):
            return "wrong mode, time or speed"
        with self.lock:
            if self.busy():
                return "a run is already going on"
            self.state, self.mode, self.message, self.stop_reason = "connecting", mode, "", ""
            self.make_picture, self.t_drive, self.t_end, self.laps, self.last_run = None, None, None, [], None
            self.wheel, self.speed, self.line = 50, 0, "-"
            self.phone_seen = time.monotonic()
            self.thread = threading.Thread(target=self._run, args=(mode, seconds, max_speed), daemon=True)
            self.thread.start()
        return ""

    def stop(self, reason: str = "stopped on the phone") -> None:
        if self.busy() and not self.stop_reason:
            self.stop_reason = reason

    def lap(self) -> None:
        with self.lock:
            if self.state == "driving" and self.mode != "sim":
                now = time.monotonic() - self.t_drive
                if not self.laps or now - self.laps[-1] > 1:                    # a double tap is not a lap
                    self.laps.append(round(now, 1))

    def save(self, laps: float, off: int, note: str) -> str:
        if not (0 <= laps <= 99 and 0 <= off <= 99):
            return "laps and times off must be 0 to 99"
        run = self.last_run
        if run is None or self.busy():
            return "no finished run"
        times = [round(b - a, 1) for a, b in zip([0.0, *self.laps], self.laps)]
        result, _ = save_result(run, laps, off, note[:200], times)
        self.last_run = None
        self.message = f"Saved. Recording {result['recording']}, line seen {result['line_seen_percent']}%."
        return ""

    def status(self) -> dict:
        self.phone_seen = time.monotonic()
        t = 0.0 if self.t_drive is None else (self.t_end or time.monotonic()) - self.t_drive
        return {"state": self.state, "mode": self.mode, "message": self.message, "time": round(t, 1), "laps": self.laps,
                "wheel": self.wheel, "speed": self.speed, "line": self.line, "frame": self.frame,
                "ask_result": self.last_run is not None, "not_measured": not_ready(), "speed_cap": load()["car"]["speed_cap"]}

    def picture(self) -> bytes | None:
        """The newest overlay as JPEG. Drawn here, in the web thread, so the driving loop does not wait."""
        make = self.make_picture
        if make is None:
            return None
        img = make()
        if img.shape[1] > PICTURE_WIDTH:
            img = cv2.resize(img, (PICTURE_WIDTH, round(img.shape[0] * PICTURE_WIDTH / img.shape[1])),
                             interpolation=cv2.INTER_AREA)
        return cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 60])[1].tobytes()

    def runs(self) -> list[dict]:
        """The newest 20 recorded runs."""
        out = []
        for d in sorted(Path(self.out_dir).glob("race_*/"), reverse=True)[:20]:
            f = d / "result.json"
            r = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
            out.append({"name": d.name, **{k: r.get(k) for k in ("laps", "off", "seconds", "lap_times_s", "note")}})
        return out

    # --------------------------------------------------------------------- the run --
    def busy(self) -> bool:
        return self.thread is not None and self.thread.is_alive()

    def _view(self, make_picture, wheel, speed, line, sim_laps=None) -> None:
        if self.t_drive is None:
            self.t_drive = time.monotonic()
            self.state = "driving"
        self.make_picture, self.wheel, self.speed, self.line = make_picture, wheel, speed, line
        self.frame += 1
        if sim_laps is not None and sim_laps > len(self.laps):
            self.laps.append(round(time.monotonic() - self.t_drive, 1))

    def _should_stop(self) -> str:
        if self.mode == "car" and time.monotonic() - self.phone_seen > PHONE_LOST_S:
            self.stop("no phone connected - nobody could press STOP")
        return self.stop_reason

    def _run(self, mode: str, seconds: float, max_speed: float) -> None:
        try:
            if mode == "sim":
                self.message = self._simulate(seconds, max_speed)
            else:
                r = run_car(self.source, self.car_ip, self.port, seconds, max_speed, dry_run=mode == "look",
                            out_dir=self.out_dir, view=self._view, stop=self._should_stop)
                self.message = f"Ended after {r['seconds']:.1f} s: {r['reason']}"
                if not r["stopped"]:
                    self.message = "NO STOP COULD BE SENT - pick the car up!  " + self.message
                if mode == "car" and self.t_drive is not None:
                    self.last_run = r["run_dir"]
        except SystemExit as e:                  # run_car's way to say "camera not found" and the like
            self.message = str(e)
        except Exception as e:                   # the phone must see what went wrong; the car was stopped by run_car
            self.message = f"ERROR: {type(e).__name__}: {e}"
        finally:
            self.speed, self.t_end, self.state = 0, time.monotonic(), "ready"
            print(self.message)

    def _simulate(self, seconds: float, max_speed: float) -> str:
        keep, due = dict(CFG), [time.monotonic()]

        def view(*args):                         # the simulator is faster than reality: wait for the clock
            self._view(*args)
            due[0] = max(due[0] + 1 / SIM["fps"], time.monotonic() - 0.2)
            time.sleep(max(0.0, due[0] - time.monotonic()))
        try:
            r = race(seconds, random.choice(list(TRACKS)), max_speed=max_speed, view=view, stop=self._should_stop)
        finally:
            CFG.update(keep)                     # the simulator changes the camera numbers
        return f"Simulator {r['track']}: {r['laps']} laps in {r['seconds']:.0f} s" + (", LEFT THE ROAD" if r["off_track_frames"] else "")


def make_handler(app: App):
    class Handler(BaseHTTPRequestHandler):
        timeout = 10

        def answer(self, code: int, body: bytes, kind: str = "application/json", **headers) -> None:
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for k, v in headers.items():
                self.send_header(k.replace("_", "-"), v)
            self.end_headers()
            self.wfile.write(body)

        def answer_json(self, data, code: int = 200) -> None:
            self.answer(code, json.dumps(data).encode())

        def do_GET(self) -> None:
            path = self.path.split("?")[0]
            if path == "/":
                self.answer(200, PAGE.read_bytes(), "text/html; charset=utf-8")
            elif path == "/status":
                self.answer_json(app.status())
            elif path == "/picture.jpg":
                jpg = app.picture()
                self.answer(200, jpg, "image/jpeg") if jpg else self.answer(404, b"")
            elif path == "/runs":
                self.answer_json(app.runs())
            elif path.startswith("/runs/"):
                self.send_run_file(path.split("/")[2:])
            else:
                self.answer(404, b"")

        def send_run_file(self, parts: list[str]) -> None:
            allowed = {"overlay.mp4": "video/mp4", "original.mp4": "video/mp4", "controls.csv": "text/csv"}
            names = {r["name"] for r in app.runs()}                 # only these: no way out of the folder
            if len(parts) != 2 or parts[0] not in names or parts[1] not in allowed:
                return self.answer(404, b"")
            f = Path(app.out_dir) / parts[0] / parts[1]
            if app.busy() or not f.exists():                        # a big download would disturb the driving
                return self.answer(409, b"not now")
            self.answer(200, f.read_bytes(), allowed[parts[1]],
                        Content_Disposition=f'attachment; filename="{parts[0]}_{parts[1]}"')

        def do_POST(self) -> None:
            if self.path == "/stop":                                # first and without any condition
                app.stop()
                return self.answer_json({"ok": True})
            try:
                data = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 2000)) or b"{}")
                if str(data.get("pin", "")) != app.pin:
                    time.sleep(0.5)                                 # makes guessing slow
                    return self.answer_json({"error": "wrong PIN"}, 403)
                if self.path == "/start":
                    error = app.start(str(data["mode"]), float(data["seconds"]), float(data["max_speed"]))
                elif self.path == "/lap":
                    error = app.lap() or ""
                elif self.path == "/save":
                    error = app.save(float(data["laps"]), int(data["off"]), str(data.get("note", "")))
                else:
                    return self.answer(404, b"")
            except (ValueError, KeyError, TypeError, AttributeError) as e:
                return self.answer_json({"error": f"bad request: {e}"}, 400)
            self.answer_json({"error": error} if error else {"ok": True}, 409 if error else 200)

        def log_message(self, *_) -> None:
            pass
    return Handler


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address) -> None:
        pass                                     # a phone that disappears in the middle of a picture is normal


def my_addresses(car_ip: str) -> list[str]:
    """Addresses of this computer that a phone could use."""
    found = []
    for target in (car_ip, "8.8.8.8"):           # which of our addresses would talk to it? (nothing is sent)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            try:
                s.connect((target, 9))
                found.append(s.getsockname()[0])
            except OSError:
                pass
    try:
        found += socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        pass
    return [a for a in dict.fromkeys(found) if not a.startswith("127.")]


def main() -> None:
    ap = argparse.ArgumentParser(description="Smartphone app for the RC car")
    ap.add_argument("--source", default=CAR["video_url"], help="RTSP URL of the car, or a video file")
    ap.add_argument("--car-ip", default=CAR["ip"])
    ap.add_argument("--port", type=int, default=CAR["port"], help="UDP port of the car")
    ap.add_argument("--web-port", type=int, default=8000)
    ap.add_argument("--pin", default=f"{random.SystemRandom().randrange(10000):04}", help="default: a new random one")
    ap.add_argument("--out-dir", default="output")
    args = ap.parse_args()
    app = App(args.source, args.car_ip, args.port, args.out_dir, args.pin)
    try:
        server = Server(("0.0.0.0", args.web_port), make_handler(app))
    except OSError as e:
        raise SystemExit(f"Cannot open web port {args.web_port} ({e}). Is the app already running? Try --web-port 8001")
    print("On the phone (same WiFi as this computer) open:")
    for a in my_addresses(args.car_ip) or ["<address of this computer>"]:
        print(f"    http://{a}:{args.web_port}")
    print(f"PIN for Start: {args.pin}\nCtrl+C here stops the car and ends the app.", flush=True)
    try:
        server.serve_forever(poll_interval=0.2)
    except KeyboardInterrupt:
        print("Ending ...")
    finally:
        app.stop("the app on the computer was closed")
        if app.thread:
            app.thread.join(timeout=15)
        server.server_close()


if __name__ == "__main__":
    main()
