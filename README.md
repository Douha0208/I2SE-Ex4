# Ex4 – The Amazing Race: Real-time Autonomous Control of RC Cars

Intro to Software Engineering (I2SE), Exercise 4, Ariel University.
Team: Doha Gabali, Malak (GitHub `Malak1601`).

**A small FPV car drives a full lap by itself, in about 40 seconds.** Its camera picture goes to a laptop, the laptop finds
the dashed middle line and sends wheel and speed back. Nobody steers.

[![Demo video](docs/images/demo_frame.jpg)](docs/demo_video.mp4)

**[Demo video, 50 seconds](docs/demo_video.mp4)** (real speed; the room is blurred for privacy) ·
[Results of all races](results/README.md) · [Checklist for the live demo](docs/DEMO_CHECKLIST.md) · [Submission checklist](docs/SUBMISSION_CHECKLIST.md) · [Phone app](docs/PHONE_APP.md)

## Problem
A mini FPV RC car streams video from a front camera over WiFi. Our software must
**watch that video and drive the car by itself** (no human in the loop), completing
as many laps of a lane track as possible in **1 minute** without leaving the lane.

Minimum to pass: **one full lap in under 1 minute, staying in the lane.** The track may change.

## Scope
In scope: finding the middle line on FPV video, wheel and speed commands, an overlay video and a CSV file
`time, frame, wheel, speed`, a simulator, live control of the real car
(protocol from [naomital/my-car-control](https://github.com/naomital/my-car-control/tree/master)), a simple phone web app,
training, benchmark, tests and recorded races.

Out of scope: reverse driving, obstacles, other cars, changing the car's hardware, deep learning.

## Quick start (no car needed)
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python src/simulator.py --track tape_oval --max-speed 50     # a 60 s race in the simulator -> output/sim_*
python src/process_video.py videos/<your_video>.mp4          # yellow line, wheel and speed on a video -> output/
python src/web_app.py                                        # the phone app; choose "Simulator"
python -m unittest discover -s tests                         # 103 automatic tests, a few minutes
```
On Windows use `py -3.12 -m venv .venv` and `.venv\Scripts\activate`. Tested with Python 3.12 on Linux (WSL) and Windows.
Put the course FPV videos (the folder in the assignment) in `videos/`.

## Drive the real car
1. Charge the car, switch it on, connect the laptop to its WiFi (`WL_FPV_CAR_...`).
2. Put the car on the dashed line at the [start position](docs/images/start_position.jpg).
3. Race:

| | Ubuntu / WSL | Windows PowerShell |
|---|---|---|
| **Official minute: 60 s, then it stops by itself** | `./go.sh race` | `.\go race` |
| Look only, the car stands still | `./go.sh look 30` | `.\go look 30` |
| From the phone | `FAST_VIDEO=1 ./go.sh phone` | `$env:FAST_VIDEO="1"; .\go phone` |

Click the camera window first: **SPACE** = stop, **ENTER** = the car crossed the start line (prints the lap time).
Every run is recorded by itself. First time with a car: [docs/WINDOWS_HARDWARE_TEST.md](docs/WINDOWS_HARDWARE_TEST.md).

**All numbers to tune** are in [`config.json`](config.json); each one says if it is `measured`, `estimated`, from the `starter`
code or `chosen` by us. The driving settings are frozen (git tag `race-frozen-27dec`).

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
   height ahead (green dot) and steer toward it: the farther the point is to the side, the more wheel. Extra rules for
   the real car: slow down for a bend seen ahead, stay close to the nearest dash, and in a right U-turn first move to the
   outer side and then use full lock (the car needs a circle of 24 cm to the right, 40 cm to the left).
5. Line not seen in this frame → hold the wheel and brake at once (thin gray line in the overlay);
   not seen for more than 10 frames → full stop. When the line is back, the car speeds up again.
6. Camera images wider than 848 px are shrunk first (faster, and the thresholds fit).


### Is it the right line?
We marked the true middle line by hand in 84 random frames of the 7 course videos (`tests/lane_labels.json`). Three videos
were used for tuning, the other four only for the final score. *Correct* = the steering target is on the true line and the
wheel differs by at most 10%. Measured on 27 December 2026 with the frozen race settings:

| Frames not used for tuning | First version | Race settings |
|---|---|---|
| white board (videos 4, 7, 8) | 25/36 = 69% | **34/36 = 94%** |
| dark mat (2026110811270800) | 2/12 = 17% | **9/12 = 75%** |

An earlier version (branch `m4-web-app`) had 35/36 and 8/12, and saw no line in 24 of 24 pictures of a room without a track;
that last test was not repeated. On our own pink mat we looked at 60 random pictures of the two good laps: the line was
shown in 53 and was right in all 53; in the other 7 the dashes were out of view or cut off in a U-turn.
Small samples, so read them as "good" or "not good enough", not as exact numbers.

**Known limits**
- **Dark mat:** not reliable enough for a race.
- **Left U-turns:** the car's left circle is 40 cm wide, too wide for our mat. We drive in the direction where the U-turns go right.
- **Camera tilt matters:** check `horizon` in `config.json` on another car.
- Dashes must be about `dash_step` camera heights apart, and 3 of them must be visible to start.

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

Steering and stops were tested on the real car with the wheels in the air (24 and 25 December).

## Simulator (`src/simulator.py`)
A small simulator in Python and OpenCV, nothing extra to install. Why our own: [docs/SIMULATION_REVIEW.md](docs/SIMULATION_REVIEW.md).
- **Closed loop:** wheel and speed move the car, and the next picture shows it. **The controller is the same code** as on the real car.
- **Measured on our car:** camera 3 cm high, turning circles 40 cm left and 24 cm right, 50 cm/s at full speed, 0.56 s delay,
  dash distance and road width. Still estimated: car width, wheelbase, motor, line width.
- **Referee:** counts laps and checks that no wheel leaves the road.
- `--bad-frames 0.08` ruins 8% of the pictures, as the lecturer suggested.

Outputs: `sim_raw.mp4` (camera), `sim_overlay.mp4` (yellow line and map), `sim_controls.csv`.

**60-second races with the frozen race settings, speed cap 50%** (27 December 2026, seed 1):

| Track (lap length) | Forward | Backward |
|---|---|---|
| tape_oval (3.4 m) | 1 lap, 47.0 s | 1 lap, 41.4 s |
| test_loop (5.9 m) | 1 lap, 56.6 s | 1 lap, 55.7 s |
| oval (7.2 m) | no full lap (6.9 m) | no full lap (6.8 m) |
| s_loop (7.7 m) | no full lap (5.8 m) | no full lap (5.2 m) |

No wheel left the road in any of these races. With 8% ruined pictures on test_loop: 1 lap in 58.4 s, also on the road.
The two longest tracks are more than twice as long as our mat, so one minute is not enough there.

## Training and benchmark
**In the simulator.** `python src/benchmark.py` drives 10 races of 25 s, also with a car that is worse than ours (more delay,
weak steering, bad start). *Safe* = no wheel off and at most 85% of the free room beside the car used.
`python src/train.py` tries random settings on 4 of the races and accepts them only if they also win on 6 others it never used.

| Frozen race settings | Safe | A wheel left the road |
|---|---|---|
| speed cap 40% | 5/10 | 2/10 |
| speed cap 50% (the race) | 6/10 | 0/10 |

Training on 27 December 2026: 30 random settings against ours. 1 of the 30 passed the first race, and it was worse on the test
races (4 of 12 safe, ours 7 of 12). **Nothing better was found, so we kept our settings.**
Earlier settings had 10/10 in an easier simulator with guessed car numbers. They failed on the real car, because the real car
turns less and reacts later. The simulator found problems early; the last tuning was done on real recordings.

**On real videos.** `python src/evaluate_lane.py --videos videos [--split validation]` scores the line (table above), and
`python src/review_run.py` scores every real run. Our loop on the real car: drive, record, find the bad moment in
`overlay.mp4` and the CSV, change **one** thing, replay it on the old recordings, drive again.

## Results on the real car
Practice mat 70 x 100 cm, one lap about 3.1 m, standing start, 27 December 2026. All eleven long runs, good and bad:

| Run | First lap | Lane, judged from the phone video |
|---|---|---|
| 112651 | about 65-66 s | over the inner line at both U-turns |
| 115027 | about 47 s | over the inner line at both U-turns and in the last corner |
| 120807 | about 66 s | slightly over the inner line at both U-turns |
| 122514 | about 61-62 s | over the inner line at both U-turns |
| 124121 | about 59 s | over the inner line at the second U-turn |
| 130002 | no full lap | battery low |
| 132658 | about 52 s | over the inner line at both U-turns |
| 135404 | no full lap | stopped by itself: window light was taken for "not on the mat" (repaired) |
| **141159** | **about 47 s** | **no clear crossing; a rear wheel may touch the inner line at the second U-turn** |
| **142716** | **about 40 s** | **no crossing seen; closest about 2-4 mm from the inner line (estimate)** |
| 162502 | no full lap: about 90% in 60 s | started from the phone; speed at most 25%, probably a weak battery; not filmed from outside |

Lap times are read from the car's camera and the CSV (about +-1 s), not from a stopwatch. Only the last three runs used the
frozen settings: **2 good laps of 3; our goal is 4 of 5.** (The third had a lower speed limit.) Files and checks: [results/README.md](results/README.md).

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
src/test_wheels.py    turn the wheels by hand with the keyboard, car lifted (Linux/WSL)
go.sh, go.bat         short commands for the track (Ubuntu/WSL, Windows)
config.json           all settings to tune on the car / track
tests/                automatic tests
docs/SRS.md           Software Requirements Specification
docs/WINDOWS_HARDWARE_TEST.md  part A: install, check and measure the car
docs/TRACK_DAY.md     part B: exact commands for the track
docs/DEMO_CHECKLIST.md  one page for the live demonstration
docs/LECTURE_NOTES.md   what the lecturer said, compared with this project
docs/HANDOFF.md       status, what is missing, next steps
docs/HANDOFF_24DEC.md older handoff: installation, all commands, detailed measurements
docs/PHONE_APP.md     how to use the phone app
docs/SIMULATION_REVIEW.md  which simulators exist, why we built our own
docs/TESTING_STRATEGY.md   what is tested, how, and what is still open
videos/               input videos (not committed – large)
output/               generated results (not committed)
results/              CSV, settings and verdict of our real races; docs/demo_video.mp4 shows the best one
tools/                small programs we used to compare controller versions
```


## Assignment tasks
| # | Official task | Status |
|---|------|--------|
| 1 | Repository, problem, scope | done, this page |
| 2 | SRS | done, [docs/SRS.md](docs/SRS.md) |
| 3 | Short review of simulators | done, [docs/SIMULATION_REVIEW.md](docs/SIMULATION_REVIEW.md) |
| 4 | Simulator close to the real car | done, `src/simulator.py`, with measured car numbers |
| 5 | Control loop in the simulator | done |
| 6 | Overlay with lane center, wheel and speed on real video | done, white and pink boards; dark mat not reliable |
| 7 | Training and benchmark, simulator and real videos | done, results above |
| 8 | Testing strategy | done, [docs/TESTING_STRATEGY.md](docs/TESTING_STRATEGY.md) |
| 9 | Recorded races: original, overlay, CSV | done, 11 long runs; more with the frozen settings are planned |
| 10 | Recorded demo in class | **open**: 28 December 2026; backup video ready |
| 11 | Conclusion | below; will be completed after the demo |
| – | One lap under 60 s in the lane | reached on our practice mat (about 40 s); **open on a race board** |
| – | Smartphone web app | works on a real phone over USB (live camera and simulator); with the wheels in the air the car stopped after STOP, after the USB cable was pulled out, and after the car's WiFi was lost; a 60 s race from the phone ran and stopped by itself, but was too slow for a full lap: **a full lap from the phone is pending** |

## Conclusion
- **It works on our mat:** a simple method without deep learning drove two laps in a row under 60 s, without a clear line crossing.
- **Delay is the hardest part.** The car reacts about half a second late. Slowing down before a bend and turning at the right
  moment helped more than a better steering formula.
- **The car decides the path.** It turns right much tighter than left, so it must enter a U-turn from the outer side.
- **A good simulator lap is no proof.** Our first simulator turned too well. Measuring the car made it useful.
- **Not shown yet:** 4 good laps in 5 tries, a lap on a race board, a full lap started from the phone. **Not good enough:** the dark mat.

We used an AI assistant (Claude) for code and documents; its commits are marked. The car tests and measurements are our own.
