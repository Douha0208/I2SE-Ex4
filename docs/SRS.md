# Software Requirements Specification (SRS)
**Project:** Ex4 – The Amazing Race: autonomous FPV RC car  **Version:** 1.1, 28 December 2026 (matches the submitted program)

## 1. Introduction
### 1.1 Purpose
Specifies the requirements for software that drives a mini FPV RC car autonomously
around a lane track, using only the car's camera video.

### 1.2 Scope
The system receives the car's live video, detects the lane, computes steering (wheel)
and speed commands, and sends them to the car in real time. It also works offline on
recorded videos and in a simulation, and logs everything for benchmarking.

### 1.3 Definitions
| Term | Meaning |
|------|---------|
| FPV | First-Person View – video from a camera on the car |
| Middle line | The dashed line in the middle of the road, between the two solid edge lines |
| Wheel % | Steering command, 0 = full left, 50 = straight, 100 = full right |
| Speed % | Throttle command, 0 = stop, 100 = max forward (no reverse) |
| Lap | One full loop of the track |
| Off-track | Any wheel of the car outside the lane |

## 2. Overall description
### 2.1 Product perspective
```
 RC car camera --RTSP video--> [Laptop: detect lane -> controller] --UDP commands--> RC car
                                        |
                                web app (phone): start / STOP / live overlay / laps
```
### 2.2 Users
Students (not only CS) running a race – the system must be simple to install and use (KISS).

### 2.3 Operating environment
- Laptop with Python 3.10+, OpenCV; connected to the car's WiFi.
- Car: Tech FPV car, video `rtsp://172.16.11.1/live/ch00_1`, control UDP `172.16.11.1:23458`.
- Smartphone browser for the web app (`web_app.py` on the laptop); no internet needed. Our car's WiFi accepts only one device,
  so the phone is connected to the laptop with USB tethering ([PHONE_APP.md](PHONE_APP.md)).

### 2.4 Constraints & assumptions
- The track may change (shape, length); lane lines are visibly different from the floor.
- No human may control the car during a race.
- WiFi latency/frame drops exist; the loop must tolerate them.

## 3. Functional requirements
| ID | Requirement | Priority |
|----|-------------|----------|
| FR-1 | Read video from a file, the live car stream (RTSP), or the simulation. | Must |
| FR-2 | Detect the lane middle line in every frame and draw it in yellow. | Must |
| FR-2a | Support a white board with black lines and a dark mat with white lines (a setting). | Must |
| FR-2b | Report "not seen" instead of following another line (shoes, hands, edges, other roads). | Must |
| FR-3 | Compute Wheel % and Speed % for every frame. | Must |
| FR-4 | Draw Wheel % and Speed % on the overlay video. | Must |
| FR-5 | Send commands to the car over UDP at ≥ 20 Hz. | Must |
| FR-6 | If the lane is not seen, brake from the first frame and keep the last steering; full stop after `lost_frames`. | Must |
| FR-7 | Save original video, overlay video and CSV `time,frame,wheel,speed` at the original frame rate. | Must |
| FR-7a | Videos and CSV match frame by frame; `check_recording.py` verifies it. | Must |
| FR-8 | Run the same controller inside a simulation of the FPV car. | Must |
| FR-9 | Web app (phone): choose simulator / look only / real car, start, emergency stop, live overlay, timer. It never steers. | Must |
| FR-9a | STOP needs no PIN and is always visible; starting needs the PIN shown on the laptop. | Must |
| FR-9b | If no phone is connected for 3 s during a real run started from the web app, the car stops. | Must |
| FR-9c | After a run: enter laps and times off the lane, see the last runs, download videos and CSV. | Should |
| FR-10 | Count laps and lap times: automatic in the simulator, by a button in the web app for the real car. | Should |
| FR-11 | Benchmark script: score simulated races (`benchmark.py`) and real runs (`review_run.py`). | Must |
| FR-11a | Training: search controller settings, accept them only on races not used for the search. | Must |
| FR-11b | Guided checks and measurements of the real car (`hw_check.py`). | Should |
| FR-13 | Official race: one command drives exactly 60 s with the frozen settings, records, and stops (`go.sh race`, `go race`). | Must |
| FR-14 | A general controller for unknown tracks, with its own settings file and no track shape, turn order or times in the code (`go.sh general`). | Must |
| FR-12 | Tune parameters (thresholds, gains, speeds) from a config, no code change. | Should |

## 4. Non-functional requirements
| ID | Requirement |
|----|-------------|
| NFR-1 | Latency: frame-in to command-out ≤ 100 ms on a regular laptop. |
| NFR-2 | Processing ≥ 15 FPS. |
| NFR-3 | Safety: emergency stop from keyboard and web app; a separate watchdog stops the car when frames or commands are older than 0.3 s, or the program crashes; after 1 s it does not start again without a person. If the WiFi is down only the car itself can stop (tested on 24 and 25 December, wheels in the air: it stopped; time not measured). |
| NFR-4 | Usability: install with one `pip install -r requirements.txt`; run with one command. |
| NFR-5 | Reliability: one full lap < 60 s without leaving the lane in ≥ 4/5 attempts. |
| NFR-6 | Maintainability: small modules (detection / control / I/O), documented settings. |
| NFR-7 | The phone must not slow down the driving: pictures are made outside the control loop. |

## 5. Acceptance criteria
1. On a course FPV video, the overlay shows a correct yellow middle line in ≥ 95% of hand-labelled
   frames that were not used for tuning (`evaluate_lane.py --split validation`).
   Status with the race settings: white board 94% (34/36) - **one frame below the goal**; dark mat 75% (9/12) - **not met**.
2. In the simulation, the car finishes ≥ 1 lap in 60 s with no off-track event, on a track of about our size or longer.
   Status: met on `tape_oval` and `test_loop`, both directions. (Version 0.9 asked for 3 laps. That was reached only with the
   first, too fast car model. With the measured car and the frozen settings one lap takes 41-57 s.)
3. On the real track: one full lap < 1 minute, autonomous, staying in the lane (minimum pass).
   Status: time reached on our practice mat (about 40 s, no crossing seen in the outside video) and on three university boards (15.6-31.5 s per lap).
   On the university boards the lane was seen only from the car, so the wheels are **not verified** there.
4. All race artifacts (videos + CSV) are stored and linked in the README.
   Status: CSV, settings and results are in [results](../results/README.md); the videos are in the GitHub release linked there.

## 6. How each requirement is checked
"Computer" = automatic tests and simulator, without the car. Real car so far: steering, stops (wheels in the air) and camera, see [results](../results/README.md). It drove whole laps by itself on 26 and 27 December 2026. Best runs: home mat about 47 s and 40 s with the frozen controller; university boards 14 laps in five one-minute runs with the general controller. All runs: [results](../results/README.md).

| Requirement | Checked by | Status |
|---|---|---|
| FR-1, 3, 4, 7, 7a | `test_drive.py`, `check_recording.py` | OK on the computer and with the car camera |
| FR-2, 2a, 2b | `evaluate_lane.py`, `test_detection.py` | white board OK, dark mat not good enough |
| FR-5, 6 | `test_car_link.py`, `test_lane.py` | OK with a pretend car, and on the real car in our runs |
| FR-8, 11, 11a, 12 | `simulator.py`, `test_benchmark.py`, `test_config.py` | OK, with measured car numbers (car width, wheelbase, motor and line width are still estimated) |
| FR-9 to 9c, 10 | `test_web_app.py`, and used in a phone-size browser | OK with a pretend car. Real phone over USB: simulator and live camera work (27 December). START, STOP and lost phone (cable pulled out) with the real car: passed on 27 December, wheels in the air, stopping time not measured. A 60 s race on the mat from the phone ran and stopped by itself, but reached only about 90% of a lap. A full lap started from the phone was **not reached** |
| FR-11b | `test_hardware_tools.py` | OK with a pretend car, and used on the real car |
| FR-13 | race command with a recorded video and a pretend car | OK: five one-minute runs of the real car stopped by themselves after 60 s (general controller, 27 December) |
| FR-14 | `test_path_controller.py`, simulator, five one-minute runs at the university | OK, weak point: U-turns tighter than about 12 cm radius |
| NFR-1, 2, 7 | recorded videos played as a live camera, 0, 1 and 3 phones watching | newest picture to command: 95% under 30 ms, 25 pictures/s on our development computer; WiFi and camera delay not included |
| NFR-3 | `test_car_link.py`, `test_web_app.py` | OK with a pretend car. Real car, wheels in the air, from the laptop: passed on 24 and 25 December. From the phone on 27 December, wheels in the air: STOP, cable pulled out and car WiFi lost all stopped the wheels; the 3 s limit was not timed |
| NFR-4 | installed and tested with Python 3.12 on Linux and Windows | OK |
| NFR-5 (our own goal, not from the assignment) | real runs | time: 5 of 5 one-minute runs had at least 2 laps, each under 60 s. Lane: verified from outside only on the home mat (2 laps) |

See [TESTING_STRATEGY.md](TESTING_STRATEGY.md) for the whole plan.

## 7. Answered questions
- Answered: a phone cannot join the car's WiFi together with the laptop; USB tethering works.
- Answered: the motor starts at throttle byte 144-150; about 20 cm/s at speed 40%.
