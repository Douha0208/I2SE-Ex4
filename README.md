# Ex4 - The Amazing Race: autonomous FPV RC car

Introduction to Software Engineering (I2SE), Exercise 4, Ariel University.

## Authors
- מלאק חטיב ([Malak1601](https://github.com/Malak1601))
- דוחא גבאלי ([Douha0208](https://github.com/Douha0208))

## About
A small RC car drives around a track by itself. Its front camera sends video to a laptop, the laptop finds the dashed middle line and sends
steering and speed back. Nobody steers.

## Demonstration videos

| 1. What the car sees (computer screen) | 2. The car on the track (from above) |
|---|---|
| [![Video 1](docs/images/video_01.jpg)](demo/01_FPV_Demonstration.mp4) | [![Video 2](docs/images/video_02.jpg)](demo/02_Autonomous_Race.mp4) |
| **[01_FPV_Demonstration.mp4](demo/01_FPV_Demonstration.mp4)** (48 s) | **[02_Autonomous_Race.mp4](demo/02_Autonomous_Race.mp4)** (44 s) |
| University, 27 December 2026, run 181835, general controller, white table board. The 60 s race had 3 full laps: 15.9, 15.6 and 16.5 s. The screen recording begins at second 11.9: it shows the end of lap 1, laps 2 and 3 complete, and most of lap 4. | Pink course track, recorded **at home**, 27 December 2026, run 142716, frozen controller. One full lap in about 40 s. |

If GitHub does not play a video, press **Download raw file** on its page. The two videos show **different runs**. Both are at real speed, without
sound, and the surroundings are blurred for privacy. The bar at the bottom of each video was added afterwards; its times come from the run's CSV file.

## Results

| Where | Controller | Result on the real car | Was the lane checked from outside? |
|---|---|---|---|
| At the university: pink course track, white table board, pink table board | general, speed limit 30% | **five 60 s runs: 3, 3, 3, 3 and 2 full laps**, 15.6 to 31.5 s per lap | **no**: no outside video, so wheels touching a side line cannot be excluded |
| Pink course track, driven at home | frozen | 2 laps with the same settings: about 47 s and **about 40 s** | yes: no crossing seen in the 40 s lap; a short touch is possible in the 47 s lap |
| University white board | frozen | 1 lap in about 44 s | yes: **a rear wheel was on or over the inner line** |
| Pink course track, driven at home, started from the phone | frozen | about 90% of a lap in 60 s | no |

**The pink course track:** the track we drove at home has exactly the same layout as the pink track used in the classroom. It is not a separate
homemade track. "At home" and "at the university" only say where a run was recorded.

We have no recording of a judged competition race, so we do not claim one. All runs, also the failed ones: **[results/README.md](results/README.md)**.
Original videos, overlay videos and CSV files: [release race-evidence](https://github.com/Douha0208/I2SE-Ex4/releases/tag/race-evidence)
and [results/races](results/races).

## Problem and scope
**Problem.** Drive a mini FPV car around a lane track using only its camera, with no human in the loop. Complete as many laps as possible in
one minute without leaving the lane. The minimum is one full lap in under one minute. The track may change.

**In scope:** middle-line detection on FPV video, steering and speed control, overlay video and CSV, a simulator, the real car, a simple phone web app,
training, benchmark, tests and recorded races.
**Out of scope:** reverse driving, obstacles, other cars, hardware changes, deep learning.

## Install
Python 3.12, tested on Linux (Ubuntu in WSL) and Windows 11.
```bash
git clone https://github.com/Douha0208/I2SE-Ex4.git
cd I2SE-Ex4
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```
Windows PowerShell: `py -3.12 -m venv .venv`, then `.venv\Scripts\pip install -r requirements.txt`. In the commands below write
`.venv\Scripts\python` instead of `.venv/bin/python`, and `.\go` instead of `./go.sh`.
If no window opens on Ubuntu: `sudo apt install -y python3-venv libsm6 libice6 libgl1 libglib2.0-0 libxkbcommon-x11-0 libfontconfig1`

## Run without a car
| What | Command |
|---|---|
| Simulator, 60 s race | `.venv/bin/python src/simulator.py --track tape_oval --max-speed 50` |
| Simulator with the general controller | `I2SE_CONFIG=config_general.json .venv/bin/python src/simulator.py --track tape_oval --max-speed 30` |
| Overlay on a recorded video | `.venv/bin/python src/process_video.py my_video.mp4` |
| Phone web app (choose "Simulator") | `.venv/bin/python src/web_app.py` |
| All automatic tests (111, about 4 minutes) | `.venv/bin/python -m unittest discover -s tests` |

Results are written to `output/`. In PowerShell set the settings file first: `$env:I2SE_CONFIG="config_general.json"`.

## Drive the real car
1. Charge the car, switch it on, and connect the laptop to its WiFi (`WL_FPV_CAR_...`).
2. First time with a car: check that it stops, wheels in the air: `./go.sh stops`. Full guide: [docs/WINDOWS_HARDWARE_TEST.md](docs/WINDOWS_HARDWARE_TEST.md).
3. Put the car on a dash, pointing along the line. One person stays next to it.
4. Start a race. It lasts 60 s, stops by itself and is recorded in `output/race_<time>/`.

| What | Command |
|---|---|
| **Race on a new track** (general controller) | `./go.sh general 30` |
| Race on the pink course track (frozen controller) | `./go.sh race` |
| Only look, the car stands still | `./go.sh look 30` |
| From the phone ([setup](docs/PHONE_APP.md)) | `FAST_VIDEO=1 ./go.sh phone` |
| Write down what you saw | `./go.sh review --laps 3 --off 0 --note "white board"` |

Click the camera window first: **SPACE** stops the car, **ENTER** marks a lap.

## How it works
```
car camera -> find the dashed line -> controller -> wheel % and speed % -> watchdog -> car
     ^                                                                            |
     +-------------------------- the next picture ---------------------------------+
```
- **Line detection:** find dark marks on the mat, place them on the flat floor, and choose the row of dashes that starts near the car.
  No good row means "not seen"; the program does not guess. No deep learning.
- **Control:** steer toward a point on the line ahead (wheel 0 = left, 50 = straight, 100 = right), and slow down when the line bends.
- **Two controllers:** a *frozen* one tuned to the pink course track, and a *general* one for unknown tracks that uses the car's measured
  turning circles and delay. Both use the same detection.
- **Safety:** a separate process stops the car when pictures or commands stop coming.

Details, diagram, measurements and safety rules: **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)**.

## Simulator, training and benchmark
**Simulator.** Our own closed-loop simulator (Python, OpenCV) draws the camera picture, moves the car by the commands, counts laps and checks
approximately that the car stays on the road: distance of the car's middle from the middle line, not the four wheels
([details](docs/SIMULATION_REVIEW.md#how-the-simulator-checks-the-lane)). It runs the same detection and control code as the real car. Why not an existing one: [docs/SIMULATION_REVIEW.md](docs/SIMULATION_REVIEW.md).

Simulated 60 s races (**simulation, not the real car**), seed 1, forward / backward:

| Track (lap length) | Frozen, limit 50% | General, limit 30% |
|---|---|---|
| tape_oval (3.4 m) | 1 lap: 47.0 / 41.4 s | 1 lap: 31.0 / 31.6 s |
| test_loop (5.9 m) | 1 lap: 56.6 / 55.7 s | 1 lap: 53.0 / 53.4 s |
| oval (7.2 m) | no full lap | no full lap |
| s_loop (7.7 m) | no full lap | no full lap |

By this check the car never left the road in these 16 races. The frozen controller was simulated with a delay of 0.56 s, the general one with
the delay measured later with the fast video option (0.28 s), so the columns do not compare the two controllers alone.

**Benchmark.** `src/benchmark.py` drives 10 races of 25 s, also with a car that is worse than ours. *Safe* means never off the road by the same check and at most
85% of the free room used.

| Settings | Safe | Off the road |
|---|---|---|
| Frozen, limit 40% / 50% | 5 of 10 / 6 of 10 | 2 of 10 / 0 of 10 |
| General, limit 30% / 40% | 10 of 10 / 10 of 10 | 0 of 10 / 0 of 10 |

The bends in these simulated tracks are wider than the U-turns of the pink course track, so this does not show how the car handles very tight U-turns.
The two longest tracks are too long for one lap in a minute at these speeds.

**Training.** `src/train.py` tries random settings on 4 races and accepts them only if they also win on 6 other races. The last training (30 tries) found nothing better
than the frozen settings, so we kept them.

**Real videos.** We marked the middle line by hand in 84 pictures of the course videos. On pictures not used for tuning, the detection was right in
**34 of 36 (94%)** on the white board and **9 of 12 (75%)** on the dark mat. In pictures without any track it correctly reported nothing in
**20 of 24 (83%)**. To repeat this: **[videos/README.md](videos/README.md)** has the links to the official course videos, the commands and the expected numbers. In the five one-minute university runs the line was
seen in 94 to 98% of the pictures.

## Known limits
- **Camera focal value is estimated** (0.47 of the picture width, about 94 degrees), not measured on our car. An error there makes all forward distances wrong
  ([details](docs/ARCHITECTURE.md#6-what-we-measured-on-our-car)).
- **The simulator checks the lane only approximately** (one point and an estimated car width).
- **Lane not proven at the university.** The best runs were not filmed from outside.
- **Speed limit 30.** At limit 40 the general controller drove 2 laps and then left the mat.
- **Very tight U-turns** (radius under about 12 cm) are hard: the car itself cannot turn tighter to the right, and to the left it needs even more room.
- **Dark mat:** the detection is not reliable enough for a race.
- **White boards** have no automatic "off the board" stop. A person must stand next to the car.
- **Phone:** start and STOP work on the real car, but a full lap started from the phone was not reached.

## Assignment tasks
| # | Task | Status | Where |
|---|---|---|---|
| 1 | Repository, problem, scope | done | this page |
| 2 | SRS | done | [docs/SRS.md](docs/SRS.md) |
| 3 | Review of simulators | done | [docs/SIMULATION_REVIEW.md](docs/SIMULATION_REVIEW.md) |
| 4 | Simulator close to the real car | done | [src/simulator.py](src/simulator.py) |
| 5 | Control loop in the simulator | done | [src/simulator.py](src/simulator.py), same controllers as on the car |
| 6 | Overlay: lane center, wheel, speed | done | [video 1](demo/01_FPV_Demonstration.mp4), [src/process_video.py](src/process_video.py) |
| 7 | Training and benchmark, simulation and real video | done | [src/train.py](src/train.py), [src/benchmark.py](src/benchmark.py), [src/evaluate_lane.py](src/evaluate_lane.py) ([videos](videos/README.md)) |
| 8 | Testing strategy | done | [docs/TESTING_STRATEGY.md](docs/TESTING_STRATEGY.md) |
| 9 | Recorded races: original, overlay, CSV | done | [results](results/README.md) and the release |
| 10 | Recorded demonstration in class | partly: the university runs are recorded from the car and the screen, not from outside | [video 1](demo/01_FPV_Demonstration.mp4) |
| 11 | Conclusion with results | done | below |
| - | Simple phone web app | done | [docs/PHONE_APP.md](docs/PHONE_APP.md) |
| - | One lap under 60 s in the lane | done on the pink course track, recorded at home (about 40 s, no crossing seen); in the runs at the university the time is reached, the lane is not verified from outside | [results](results/README.md) |

## Conclusion
A simple method without deep learning is enough: find the dashes, look a little ahead, slow down before a bend. With it the car drove up to three laps
in a minute at the university, on the pink course track and on a white board it had not been tuned for.

- **Delay was the hardest part.** The car reacts 0.25 to 0.55 s late. Calculating where it will be when the command arrives helped more than a different steering formula.
- **Tuning to one track does not carry over.** The frozen controller did a lap without a visible crossing on the pink course track (recorded at home), but no clean lap on the other boards we tried at the university. The general controller, built from measured
  car data, did not need any change between the boards.
- **A good simulator lap is no proof.** Our first simulated car turned too well. It became useful after we measured the real car.
- **We should have filmed every university run from above.** Without that, we can show the laps and the times, but not that every wheel stayed in the lane.

## Repository
```
demo/       the two demonstration videos
src/        lane.py (detection, frozen controller), path_controller.py (general controller), drive_car.py (real car),
            car_link.py (watchdog), simulator.py, benchmark.py, train.py, evaluate_lane.py, web_app.py (phone), recorder.py, ...
tests/      automatic tests
docs/       SRS, architecture, testing strategy, simulator review, phone app, hardware guide; archive/ = history, not part of the documentation
videos/     how to get the course videos for the real-video benchmark (the videos are not in Git)
results/    CSV, settings and verdict of every long real run
tools/      small programs to compare controller versions
config.json, config_general.json    all settings, each with its source (measured, estimated, starter code, chosen)
go.sh, go.bat                       short commands for Ubuntu/WSL and Windows
```

## Credits
**Doha Gabali:** started the project; first lane detection, simulator and real-car driver; measured the car (camera, turning circles, delay, speed);
most of the steering development on the pink track (prediction, bends, U-turns, off-mat stop), up to the first full lap on the real car; lecture notes.
**Malak:** settings file, watchdog, synchronized recording; detection by floor geometry and its hand-made labels; hardware checks, benchmark and training;
phone web app; last U-turn repair, general controller; the races of 27 December, results and documents.
Car protocol: course starter code [naomital/my-car-control](https://github.com/naomital/my-car-control/tree/master).
We used an AI assistant (Claude) for code and documents; its commits are marked. The car tests and measurements are our own.
