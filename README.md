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
- [x] **2a** Real-time middle-line + wheel/speed overlay on an FPV video (`src/process_video.py`) – works on the course videos 4–8.
- [x] **2b** Simulation of the FPV car with our controller driving it (`src/simulator.py`) – 3 laps in 60 s, never off the road.

## Quick start
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python src/process_video.py videos/<your_video>.mp4          # -> output/
python src/process_video.py videos/<your_video>.mp4 --debug  # also writes the line mask
python src/simulator.py                                      # 60 s simulated race -> output/sim_*
python src/simulator.py --track oval --seconds 30
```
Put the course FPV videos (from the Drive folder in the assignment) in `videos/`.
**All numbers to tune** (steering, throttle, speed cap, controller, safety times, simulator) are in
[`config.json`](config.json). Each one says if it is `measured`, `estimated`, from the `starter` code or
`chosen` by us; `python src/config.py` lists the ones that are still guesses. Detection thresholds are
in `CFG` at the top of `src/lane.py`.

Tests: `python -m unittest discover -s tests`

Windows and the real car, step by step: [docs/WINDOWS_HARDWARE_TEST.md](docs/WINDOWS_HARDWARE_TEST.md)

## How it works (KISS)
The course track is a **white mat** with **black solid edge lines** and a **black dashed
middle line**. Like the example in the assignment, the yellow "middle line" is that dashed line.
1. **Mask:** black pixels that lie on the white mat (the floor and the room are ignored).
2. **Blobs:** small blobs = dashes, long blobs = edge lines (blue dots in the overlay).
3. **Middle line:** chain the dashes from the car forward → yellow line. Pieces of the same
   dash are merged; a few start dashes near the car are tried and the first one that continues
   into a row of ≥3 dashes wins (a piece of an edge line or a shoe does not).
4. **Controller ("follow the carrot"):** pick the point on the yellow line 40% of the image
   height ahead (green dot) and steer toward it:
   `wheel = 50 + 50·angle/55°`, `speed = 60 − 30·|steer|` (slower in turns), smoothed.
5. Line not seen in this frame → hold the wheel and brake at once (thin gray line in the overlay);
   not seen for more than 10 frames → full stop. When the line is back, the car speeds up again.
6. Camera images wider than 848 px are shrunk first (faster, and the thresholds fit).

Results on the course videos 4–8: a line is drawn from the current frame in 96.1%
of 5,268 frames (no line in 205; lost for more than 10 frames in a row in 8).
A drawn line is not always the right line: in a check by eye of 78 sampled frames, 7 had a clearly
wrong target. The dark printed mat is **not supported yet**. Known issue: when the car points off the mat (in the videos a person was
driving), the line may start on a piece of the edge line.

## Simulator (`src/simulator.py`)
A small simulator in pure Python + OpenCV (no game engine to install – KISS):
- **Track:** a top-down picture of a white mat with black solid edges and a black dashed
  middle line, like the course mat (`s_loop` with an S-bend like `demo2`, or `oval`).
- **Camera:** a low (5 cm), wide-angle (110°) pinhole camera, 848×478 like the real car;
  each frame is the mat seen in perspective, with blur and noise.
- **Car:** bicycle model – wheel% → front wheels ±30°, speed% → up to 1 m/s, with
  80 ms command delay and a motor that needs ~0.3 s to reach the speed.
- **Referee:** counts laps and lap times and checks if the car leaves the road.
- **The controller is the same code** (`lane.py`) that runs on the real videos.

Outputs: `sim_raw.mp4` (camera), `sim_overlay.mp4` (yellow line + map), `sim_controls.csv`.

| Track | Top speed | Laps in 60 s | Lap time | Max distance from middle line |
|-------|-----------|--------------|----------|-------------------------------|
| s_loop (7.7 m) | 60% | 3 | 15.1–15.9 s | 8–10 cm (edge at 15 cm) |
| oval (7.2 m) | 60% | 4 | 13.8–14.2 s | 8.1 cm |

(The camera noise is random, so the numbers change a little from run to run.)

Still to make it closer to the real car: measure the real camera height/angle, road width,
top speed and steering of the car, and put them in `config.json` → `simulator`. (The course videos
suggest that the real road is about half as wide, compared to the camera height, as in our simulator.)

## Driving the real car (`src/drive_car.py`)
```
car camera --RTSP--> lane.py (middle line -> wheel%/speed%) --UDP 20x/s--> car
```
Protocol from the course starter code
([naomital/my-car-control](https://github.com/naomital/my-car-control/tree/master)):
video `rtsp://172.16.11.1/live/ch00_1`, commands UDP `172.16.11.1:23458` (16-byte packet,
steering byte 9, throttle byte 10, XOR checksum byte 14; `0x80` = center / stop).

- Camera frames are read in a background thread; only the newest is used (no lag build-up).
- Commands are sent every 50 ms by a **separate watchdog process** (`src/car_link.py`), so the car is
  stopped even if the driving program freezes or crashes:

| What happens | Reaction |
|---|---|
| Ctrl+C, or SPACE/Q with `--show`, or time is up | stop is sent 10 times |
| no new frame or command for 0.3 s, or a UDP error | stop; drive on when it is fine again |
| the same for 1 s | stop **for good**, the run ends, a person must restart it |
| driving program crashed / closed | stop is sent 10 times |
| **WiFi is down** | no stop can reach the car! We must test if the car stops by itself |

- Every run is recorded in `output/race_<time>/`: `original.mp4`, `overlay.mp4`, `controls.csv`.
  Frame N in both videos = row N in the CSV, also for frames the controller skipped (`processed`=0).
  Check a run with `python src/check_recording.py output/race_<time>`.

**Test without a car** – a video plays as the camera and `fake_car.py` receives the commands:
```bash
python src/fake_car.py                                          # terminal 1
python src/drive_car.py --source videos/7.mp4 --car-ip 127.0.0.1  # terminal 2
```
Tested only with this fake car. **Not tested on the real car yet.**

### First day with the car – checklist
1. Connect the laptop to the car's WiFi (`FPV-XXXX`); open the RTSP URL in VLC to check video.
2. `python src/drive_car.py --dry-run --show` – watch the yellow line, nothing is sent.
3. **Lift the car off the ground**, run `python src/drive_car.py --seconds 10`:
   do the wheels turn the right way? If not, set `invert_steering` in `config.json`.
4. Find the throttle where the car starts moving and the comfortable top speed → set
   `throttle_start` and `throttle_full` in `config.json`.
5. Measure camera height, road width and car speed → update `config.json`.
6. On the track: start with the default `speed_cap` (40%), then raise it while it stays in the lane.

## Repository layout
```
src/lane.py           detection + controller + overlay drawing
src/process_video.py  run on a video file -> overlay mp4 + controls csv
src/simulator.py      FPV car simulator driven by the same controller
src/drive_car.py      drive the real car: camera -> controller -> car_link, + record the race
src/car_link.py       watchdog process: UDP packets to the car, safety stops
src/recorder.py       original.mp4 + overlay.mp4 + controls.csv that match frame by frame
src/check_recording.py  checks a recorded run
src/config.py         reads config.json and lists what is still a guess
src/fake_car.py       pretend to be the car (prints the commands) for testing
config.json           all settings to tune on the car / track
tests/                automatic tests
docs/SRS.md           Software Requirements Specification
docs/WINDOWS_HARDWARE_TEST.md  testing the real car on Windows
videos/               input videos (not committed – large)
output/               generated results (not committed)
```

## Task list (from the assignment)
| # | Task | Status |
|---|------|--------|
| 1 | Repo + problem + scope (this README) | done |
| 2 | SRS document | draft – `docs/SRS.md` |
| 3 | Short technical review of related simulations | todo |
| 4 | Find/construct the simulation (close to real video + control) | first version – `src/simulator.py` |
| 5 | Control loop in the simulation | works – 3 laps / 60 s |
| 6 | Overlay of lane center + Wheel/Speed on a real RC video | works on the white course boards (videos 4–8), not on the dark mat |
| 7 | Training mechanism & benchmark (sim + real videos) | todo |
| 8 | Testing strategy | todo |
| 9 | Races recorded: original video, overlay video, CSV | recorder ready (`drive_car.py`), races need the car |
| 10 | Recorded in-class demo | todo |
| 11 | Conclusion: short description of results | todo |

## Team
- _names / IDs here_
