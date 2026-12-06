# Ex4 – The Amazing Race: Real-time Autonomous Control of RC Cars

Intro to Software Engineering (I2SE) – Exercise 4.

## Problem
A mini FPV RC car streams video from a front camera over WiFi. Our software must
**watch that video and drive the car by itself** (no human in the loop), completing
as many laps of a lane track as possible in **1 minute** without leaving the lane.

Minimum to pass: **one full lap in under 1 minute, staying in the lane.**

## Scope
In scope:
- Lane detection on FPV video: find the lane **middle line** and draw it in yellow.
- Controller that turns the middle line into **Wheel %** (50 = straight, >50 = right)
  and **Speed %** (0 = stop, no reverse).
- Overlay video + CSV log `<time, frame, wheel, speed>` at the original frame rate.
- A **simulation** that looks and steers as close as possible to the real car, used
  to develop and test the controller before the real car.
- Live control of the real car (UDP commands, based on
  [naomital/my-car-control](https://github.com/naomital/my-car-control/tree/master)).
- A simple **web app** (opens on a smartphone) to start/stop a run and watch the overlay.
- Benchmark + testing strategy, recorded races, and a recorded in-class demo.

Out of scope: reverse driving, obstacle avoidance, other cars on the track, deep-learning
training (only if the simple approach is not good enough).

## Gate to get a car (preliminary requirements)
- [x] **2a** Real-time middle-line + wheel/speed overlay on an FPV video (`src/process_video.py`) – works on a synthetic video, still needs tuning on the real course videos.
- [ ] **2b** Simulation of the FPV car with our controller driving it.

## Quick start
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python src/process_video.py videos/<your_video>.mp4          # -> output/
python src/process_video.py videos/<your_video>.mp4 --debug  # also writes the line mask
```
Put the course FPV videos (from the Drive folder in the assignment) in `videos/`.
Thresholds and controller gains are in `CFG` at the top of `src/lane.py`.

## How it works (KISS)
1. Crop the bottom of the frame (road in front of the car).
2. Mask the lane-line pixels (white / yellow).
3. On ~10 horizontal scan-lines find the left and right edges; the middle is their midpoint
   (if one side is missing, use the learned lane width).
4. Fit a straight line through the middle points →
   `steer = kp·offset + kh·heading`, `wheel = 50 + 50·steer`,
   `speed = max − (max−min)·|steer|` (slow down in turns).

## Repository layout
```
src/lane.py           detection + controller + overlay drawing
src/process_video.py  run on a video file -> overlay mp4 + controls csv
docs/SRS.md           Software Requirements Specification
videos/               input videos (not committed – large)
output/               generated results (not committed)
```

## Task list (from the assignment)
| # | Task | Status |
|---|------|--------|
| 1 | Repo + problem + scope (this README) | done |
| 2 | SRS document | draft – `docs/SRS.md` |
| 3 | Short technical review of related simulations | todo |
| 4 | Find/construct the simulation (close to real video + control) | todo |
| 5 | Control loop in the simulation | todo |
| 6 | Overlay of lane center + Wheel/Speed on a real RC video | first version |
| 7 | Training mechanism & benchmark (sim + real videos) | todo |
| 8 | Testing strategy | todo |
| 9 | Races recorded: original video, overlay video, CSV | todo |
| 10 | Recorded in-class demo | todo |
| 11 | Conclusion: short description of results | todo |

## Team
- _names / IDs here_
