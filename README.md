# Ex4 – The Amazing Race: Real-time Autonomous Control of RC Cars

Intro to Software Engineering (I2SE) – Exercise 4.

> **Branch `race-pink-track`:** the version that drives the real car. **Start with [docs/HANDOFF.md](docs/HANDOFF.md)** (status on 27 December 2026: what is ready, what is missing).
> The course-video scores below were measured with the earlier settings (branch `m4-web-app`).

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
- [x] **2b** Simulation of the FPV car with our controller driving it (`src/simulator.py`) – 4 laps in 60 s on both tracks, never off the road.

## Quick start
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python src/process_video.py videos/<your_video>.mp4          # -> output/
python src/process_video.py videos/<your_video>.mp4 --debug  # also writes the line mask
python src/process_video.py videos/<dark mat>.mp4 --style dark
python src/simulator.py                                      # 60 s simulated race -> output/sim_*
python src/simulator.py --track oval --seconds 30
python src/benchmark.py                                      # 10 simulated races, 1 minute
python src/web_app.py                                        # the phone app, also works without a car
```
Put the course FPV videos (from the Drive folder in the assignment) in `videos/`.
**All numbers to tune** (steering, throttle, speed cap, controller, safety times, simulator) are in
[`config.json`](config.json). Each one says if it is `measured`, `estimated`, from the `starter` code or
`chosen` by us; `python src/config.py` lists the ones that are still guesses. Detection thresholds are
in `CFG` at the top of `src/lane.py`.

Tests: `python -m unittest discover -s tests`

Tested with Python 3.12 on Linux and on native Windows (with a fake car).

## How it works (KISS)
Two track styles, chosen with `track_style` in `config.json` or `--style`:
**white** (white board, black solid edges, black dashed middle line) and **dark** (printed dark mat,
white dashed middle line). Like the example in the assignment, the yellow "middle line" is the dashed line.
1. **Mask:** pixels that stand out from the mat right around them, so shadows and dark images are fine.
   On the dark mat colored paint (yellow, green, red, blue) is ignored: the dashes are white.
2. **Blobs:** long blobs = edge lines (blue dots in the overlay). Small blobs with mat all around = maybe dashes.
3. **Middle line:** the maybe-dashes are placed on the flat floor (simple perspective). There real
   dashes have about the same size and distance, and point along the line. The best row of dashes that
   starts near the car wins; one missing dash is allowed. No good row -> "not seen", never a guess.
4. **Controller ("follow the carrot"):** pick the point on the yellow line 36% of the image
   height ahead (green dot) and steer toward it:
   `wheel = 50 + 50·gain·angle/55°`, `speed = 60 − 30·|steer|` (slower in turns), smoothed.
5. Line not seen in this frame → hold the wheel and brake at once (thin gray line in the overlay);
   not seen for more than 10 frames → full stop. When the line is back, the car speeds up again.
6. Camera images wider than 848 px are shrunk first (faster, and the thresholds fit).

### Is it the right line?
We marked the true middle line by hand in 84 random frames of the 7 course videos and added 24 frames of a
room without a track (`tests/lane_labels.json`). Three videos were used for tuning, the other four only
for the final score. *Correct* = the steering target is on the true line and the wheel differs by ≤10%.

| Frames (not used for tuning) | Before | Now | Now: wrong / missed |
|---|---|---|---|
| white board (videos 4, 7, 8) | 25/36 = 69% | **35/36 = 97%** | 1 / 0 |
| dark mat (2026110811270800) | 2/12 = 17% | **8/12 = 67%** | 4 / 0 |
| room without a track (scored in both styles) | 2/24 = 8% | **24/24 = 100%** | 0 / 0 |

On the tuning videos: white 24/24, dark 9/12, no track 22/24. Repeat it with
`python src/evaluate_lane.py --videos videos [--split validation]`.
These are small samples: 12 frames of one dark video say "much better", not "exactly 67%".

**Known limits**
- **Dark mat:** when only one or two dashes of our road are visible, the row of the road next to it can win.
  Not reliable enough yet for a race on that mat.
- **Camera tilt matters.** `horizon` in `config.json` was estimated from the course videos. An error of 3% of the
  image height already costs accuracy, so check it on our car (see the Windows guide).
- Dashes must be about `dash_step` camera heights apart, and 3 of them must be visible to start.

## Simulator (`src/simulator.py`)
A small simulator in pure Python + OpenCV (no game engine to install – KISS):
- **Track:** a top-down picture of a white mat with black solid edges and a black dashed
  middle line, like the course mat (`s_loop` with an S-bend like `demo2`, or `oval`).
- **Camera:** the same numbers as the real one (`horizon`, `focal`), 5 cm high, 848×478, with blur and noise.
- **Car:** bicycle model – wheel% → front wheels ±30°, speed% → up to 1 m/s, with
  80 ms delay and a motor that needs ~0.3 s to reach the speed.
- **Sizes:** road width, dashes and lines have the same proportions to the camera height as in the course videos.
- **Referee:** counts laps and lap times and checks that no wheel leaves the road.
- **The controller is the same code** (`lane.py`) that runs on the real videos.

Outputs: `sim_raw.mp4` (camera), `sim_overlay.mp4` (yellow line + map), `sim_controls.csv`.

**Everything about the car in the simulator is still a guess** until we measure it: `hw_check.py` and
`calibrate.py` turn measurements into `config.json` values.

## Benchmark and training
`python src/benchmark.py` drives 10 races of 25 s: three tracks, both directions, and a car that is worse than we
think (more delay, weak steering, bad start). *Safe* = no wheel off and at most 85% of the free room beside the car used.

| Controller settings | Speed cap 40% | Speed cap 60% |
|---|---|---|
| M2: lookahead 0.40, gain 1.0, smooth 0.5 | 7/10 safe | 8/10 safe |
| now: lookahead 0.36, gain 1.0, smooth 0.2 | **10/10 safe** | **10/10 safe** |

`python src/train.py` (random search, about 5 minutes) looks for better settings on 4 of the races and accepts them only if
they also win on 6 others it never used. Our current values started from its result and were then
chosen by hand in a delay test, because its first winner was too sensitive to delay.

**Delay decides how fast we may drive** (simulator, worst of two tracks): 160 ms total is fine at 60%; at 240 ms
only 30% speed stays on the road; at 320 ms none does. So measure it first: `python src/hw_check.py delay`.

On real data: `evaluate_lane.py` (is it the right line?) and `review_run.py` (every real run).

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
On the real car: steering and all stops tested with the wheels in the air, camera recorded on the track. **It has not driven by itself yet.**

## Phone app (`src/web_app.py`)
A web page for the phone: choose **Simulator**, **Look only** or **DRIVE**, press Start, watch the yellow line live, press
**STOP** at any time. It counts laps, stores the result and offers the recordings. It never steers: driving is the same
code as `drive_car.py`. If the phone disappears, the car stops after 3 s. Only Python's own web server, nothing to install.
How to use it: [docs/PHONE_APP.md](docs/PHONE_APP.md). Tested with a pretend car and a phone-size browser,
**not yet with a real phone in the car's WiFi.**

### With the real car
1. [docs/WINDOWS_HARDWARE_TEST.md](docs/WINDOWS_HARDWARE_TEST.md) – numbered checklist: install on Windows, check and measure the car (no track needed).
2. [docs/TRACK_DAY.md](docs/TRACK_DAY.md) – first slow run, full lap, tuning, recording.

`python src/config.py ready` tells what is still missing before the first track test.

## Repository layout
```
src/lane.py           detection + controller + overlay drawing
src/evaluate_lane.py  is it the right line? compares with hand-made labels
src/process_video.py  run on a video file -> overlay mp4 + controls csv
src/simulator.py      FPV car simulator driven by the same controller
src/drive_car.py      drive the real car: camera -> controller -> car_link, + record the race
src/car_link.py       watchdog process: UDP packets to the car, safety stops
src/recorder.py       original.mp4 + overlay.mp4 + controls.csv that match frame by frame
src/check_recording.py  checks a recorded run
src/config.py         reads / changes config.json, lists what is still a guess
src/hw_check.py       guided checks and measurements on the real car
src/calibrate.py      tape-measure results -> simulator settings
src/benchmark.py      10 simulated races, one score
src/train.py          searches better controller settings
src/review_run.py     after a real run: recording valid? numbers, hints, list of runs
src/web_app.py        the phone app (server), web_page.html is its page
src/fake_car.py       pretend to be the car (prints the commands) for testing
go.sh, go.bat         short commands for the track (Ubuntu/WSL, Windows)
config.json           all settings to tune on the car / track
tests/                automatic tests
docs/SRS.md           Software Requirements Specification
docs/WINDOWS_HARDWARE_TEST.md  part A: install, check and measure the car
docs/TRACK_DAY.md     part B: exact commands for the track
docs/HANDOFF.md       status, what is missing, next steps
docs/HANDOFF_24DEC.md older handoff: installation, all commands, detailed measurements
docs/PHONE_APP.md     how to use the phone app
docs/SIMULATION_REVIEW.md  which simulators exist, why we built our own
docs/TESTING_STRATEGY.md   what is tested, how, and what is still open
videos/               input videos (not committed – large)
output/               generated results (not committed)
```

## Task list (from the assignment)
| # | Task | Status |
|---|------|--------|
| 1 | Repo + problem + scope (this README) | done |
| 2 | SRS document | [docs/SRS.md](docs/SRS.md) – matches the program; physical results missing |
| 3 | Short technical review of related simulations | done – [docs/SIMULATION_REVIEW.md](docs/SIMULATION_REVIEW.md) |
| 4 | Find/construct the simulation (close to real video + control) | first version – `src/simulator.py` |
| 5 | Control loop in the simulation | works – 4 laps / 60 s |
| 6 | Overlay of lane center + Wheel/Speed on a real RC video | works on the white boards (97% of unseen frames), partly on the dark mat (67%) |
| 7 | Training mechanism & benchmark (sim + real videos) | works in the simulator; repeat after measuring the car |
| 8 | Testing strategy | written – [docs/TESTING_STRATEGY.md](docs/TESTING_STRATEGY.md); levels 5–7 need the car |
| – | Smartphone web app | works with a pretend car – [docs/PHONE_APP.md](docs/PHONE_APP.md) |
| 9 | Races recorded: original video, overlay video, CSV | recorder ready (`drive_car.py`), races need the car |
| 10 | Recorded in-class demo | todo |
| 11 | Conclusion: short description of results | software part below; real races missing |

## Conclusion (so far)
**Shown on the computer:** a simple method without deep learning finds the dashed line on the white board in 97% of the
unseen test frames. The same code drives 4 laps in 60 s in our simulator without leaving the road, and with a pretend car
every tested error (frozen camera, crash, lost phone) ends in a stop.
**Not good enough:** the dark mat (67%).
**Main lesson:** delay limits the speed more than the steering formula does.
**Not known yet:** everything about the real car and track.

| Real races | Result |
|---|---|
| Best lap / laps in 60 s | _not driven yet_ |
| Times off the lane | _not driven yet_ |
| Links to the videos and CSV files | _not recorded yet_ |

## Team
- _names / IDs here_
