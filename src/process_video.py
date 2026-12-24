"""Run the lane pipeline on a recorded FPV video.

Usage:
    python src/process_video.py videos/my_run.mp4            # writes output/
    python src/process_video.py videos/my_run.mp4 --show     # also show a window
    python src/process_video.py videos/my_run.mp4 --debug    # save the line mask too

Outputs (requirement 9 in the assignment):
    output/<name>_overlay.mp4   video with yellow middle line + wheel/speed
    output/<name>_controls.csv  time,frame,wheel,speed  (one row per original frame)
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import cv2

from lane import CFG, Controller, LaneDetector, draw_overlay, line_mask


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--out-dir", default="output")
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--debug", action="store_true", help="also write the line mask + horizon row video")
    ap.add_argument("--style", choices=("white", "dark"), help="track style (default: config.json)")
    args = ap.parse_args()

    cap = cv2.VideoCapture(args.video)
    if not cap.isOpened():
        raise SystemExit(f"Cannot open {args.video}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    name = Path(args.video).stem
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(out_dir / f"{name}_overlay.mp4"), fourcc, fps, (w, h))
    mask_writer = cv2.VideoWriter(str(out_dir / f"{name}_mask.mp4"), fourcc, fps, (w, h)) if args.debug else None

    detector, ctrl = LaneDetector(args.style), Controller()
    csv_path = out_dir / f"{name}_controls.csv"
    lost = unseen = 0
    with open(csv_path, "w", newline="") as f:
        out = csv.writer(f)
        out.writerow(["time", "frame", "wheel", "speed"])
        frame_idx = 0
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            lane = detector.detect(frame)
            lost += not lane.ok
            unseen += lane.age > 0
            wheel, speed = ctrl.update(lane, w, h)
            out.writerow([f"{frame_idx / fps:.3f}", frame_idx, wheel, speed])
            vis = draw_overlay(frame, lane, wheel, speed, ctrl.target)
            writer.write(vis)
            if mask_writer:
                mask = cv2.cvtColor(line_mask(frame, detector.style)[0], cv2.COLOR_GRAY2BGR)
                y = round(CFG["horizon"] * h)        # on a straight road the edge lines point to this row
                cv2.line(mask, (0, y), (w, y), (0, 0, 255), 1)
                mask_writer.write(mask)
            if args.show:
                cv2.imshow("overlay", vis)
                if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
                    break
            frame_idx += 1

    cap.release()
    writer.release()
    if mask_writer:
        mask_writer.release()
    if args.show:
        cv2.destroyAllWindows()
    print(f"{frame_idx} frames @ {fps:.1f} fps: no line drawn from this frame in {unseen}, "
          f"lost for longer than {CFG['lost_frames']} frames in {lost}.\n"
          "(A drawn line is not always the RIGHT line - look at the overlay video.)")
    print(f"-> {out_dir / f'{name}_overlay.mp4'}\n-> {csv_path}")


if __name__ == "__main__":
    main()
