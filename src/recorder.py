"""Records a run so that the videos and the CSV always match, line by line:

    row N of controls.csv  ==  frame N of original.mp4  ==  frame N of overlay.mp4

EVERY camera frame is saved, also frames the controller skipped because a newer one was
already there. For those the CSV has processed=0 and the wheel/speed that were in force.
Writing happens in background threads, so it does not slow down the driving. The original keeps
the camera's size; the overlay is at most 848 px wide (two 1080p videos are too slow to write live).

CSV: time      seconds from the first recorded frame, taken when the frame ARRIVED
     frame     camera frame number (a jump = the recorder was too slow and lost frames)
     wheel, speed   the command in %
     processed 1 = the controller used this frame, 0 = skipped
     line      seen / lost / none (none = longer than lost_frames, the car is stopped)
"""
from __future__ import annotations

import csv
import queue
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2

from lane import CFG, draw_overlay

HEADER = ["time", "frame", "wheel", "speed", "processed", "line"]
QUEUE_FRAMES = 60                                # about 2.5 s; also limits the memory


def line_word(lane) -> str:
    return "seen" if lane.age == 0 else "lost" if lane.ok else "none"


class Recorder:
    def __init__(self, run_dir: Path, fps: float) -> None:
        self.run_dir, self.fps = Path(run_dir), fps
        self.rows, self.lost, self.error = 0, 0, ""
        self._q: queue.Queue = queue.Queue(maxsize=QUEUE_FRAMES)
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def add(self, fid: int, t: float, frame, lane, wheel: int, speed: int, target, processed: bool) -> None:
        """Never waits: if the disk is too slow the frame is lost everywhere, and counted."""
        try:
            self._q.put_nowait((fid, t, frame, lane, wheel, speed, target, processed))
        except queue.Full:
            self.lost += 1

    def _loop(self) -> None:
        writers, first, second_thread = [], None, ThreadPoolExecutor(1)
        try:
            with open(self.run_dir / "controls.csv", "w", newline="") as f:
                log = csv.writer(f)
                log.writerow(HEADER)
                while (item := self._q.get()) is not None:
                    fid, t, frame, lane, wheel, speed, target, processed = item
                    if first is None:
                        first = (fid, t)
                        full = (frame.shape[1], frame.shape[0])
                        width = min(full[0], CFG["process_width"])
                        small = (width, round(full[1] * width / full[0] / 2) * 2)     # even height
                        if width == full[0]:
                            small = full
                        four = cv2.VideoWriter_fourcc(*"mp4v")
                        writers = [cv2.VideoWriter(str(self.run_dir / f"{name}.mp4"), four, self.fps, size)
                                   for name, size in (("original", full), ("overlay", small))]
                        if not all(w.isOpened() for w in writers):
                            raise RuntimeError("cannot create the mp4 files")
                    saving = second_thread.submit(writers[0].write, frame)
                    vis = draw_overlay(frame, lane, wheel, speed, target if processed else None)
                    writers[1].write(vis if small == full else cv2.resize(vis, small, interpolation=cv2.INTER_AREA))
                    saving.result()                              # both files stay in step
                    log.writerow([f"{t - first[1]:.3f}", fid - first[0], wheel, speed, int(processed), line_word(lane)])
                    self.rows += 1
        except Exception as e:                   # a recording problem must never stop the driving
            self.error = f"{type(e).__name__}: {e}"
        finally:
            second_thread.shutdown()
            for w in writers:
                w.release()

    def close(self) -> None:
        while self._thread.is_alive():
            try:
                self._q.put(None, timeout=0.5)
                break
            except queue.Full:
                pass
        self._thread.join()
