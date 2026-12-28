import socket
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))


class FakeCar:
    """Collects the UDP packets a real car would get: [(time, steering, throttle)]."""

    def __init__(self):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.settimeout(0.1)
        self.port = self.sock.getsockname()[1]
        self.got, self.bad, self.on = [], 0, True
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def _loop(self):
        while self.on:
            try:
                p = self.sock.recv(64)
            except OSError:
                continue
            if len(p) != 16 or p[14] != p[9] ^ p[10] ^ p[11]:
                self.bad += 1
            self.got.append((time.monotonic(), p[9], p[10]))

    def moving(self):
        return bool(self.got) and self.got[-1][2] != 0x80

    def wait(self, condition, timeout):
        """Seconds until condition() is true, or None."""
        t0 = time.monotonic()
        while time.monotonic() - t0 < timeout:
            if condition():
                return time.monotonic() - t0
            time.sleep(0.005)
        return None

    def close(self):
        self.on = False
        self.thread.join()
        self.sock.close()
