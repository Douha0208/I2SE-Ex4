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
| FR-6 | When the middle line is not seen, the program reports "not seen" and does not guess a line. It slows down and stops for good after `lost_frames` (10 frames, 0.4 s). Only inside a bend it may finish the turn slowly without seeing the line, for at most 5 s. After such a stop a person must start again. The exact behavior differs between the two controllers, see 3.1. | Must |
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

### 3.1 What each controller does when the line is not seen (FR-6)
| | Frozen controller (`lane.py`, `config.json`) | General controller (`path_controller.py`, `config_general.json`) |
|---|---|---|
| On a straight or in a gentle bend | Brakes from the first frame: the speed is multiplied by 0.8 in every frame. The wheel goes **back toward straight** (20% of the way per frame); it is not held | Goes on along the **remembered line** on the floor, moved by the car's own motion, at its lowest speed (26%, or the speed limit if that is lower) |
| Stop | after more than 10 frames without the line | after more than 10 frames without the line |
| In a real bend | "Real" = the wheel was at least 15 away from 50, to the same side, in all of the last 10 frames with the line. It holds the strongest of these wheel values and drives slowly (15%, only in part of the frames) for at most 5 s | "In a bend" = the wheel is more than 15 away from 50 now. It goes on along the remembered line at its lowest speed for at most 5 s |
| Line seen again before the stop | normal driving | normal driving, if the new line fits the remembered one (within 5 cm; this check is dropped after 10 frames) |
| After the stop | speed 0 until a person starts a new run | the same |
| Line never seen since the start | no driving | no driving |

These rules concern the line only. Old pictures, old commands and a crashed program are handled by the watchdog (NFR-3).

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
2. In the simulation, the car finishes ≥ 1 lap in 60 s with no off-track event, on a track of about our size or longer. "Off-track" in the simulator is an approximate check, see [SIMULATION_REVIEW.md](SIMULATION_REVIEW.md#how-the-simulator-checks-the-lane).
   Status: met on `tape_oval` and `test_loop`, both directions. (Version 0.9 asked for 3 laps. That was reached only with the
   first, too fast car model. With the measured car and the frozen settings one lap takes 41-57 s.)
3. On the real track: one full lap < 1 minute, autonomous, staying in the lane (minimum pass).
   Status: time reached on the pink course track, recorded at home (about 40 s, no crossing seen in the outside video), and at the university on three boards, one of them the pink course track (15.6-31.5 s per lap).
   On the university boards the lane was seen only from the car, so the wheels are **not verified** there.
4. All race artifacts (videos + CSV) are stored and linked in the README.
   Status: CSV, settings and results are in [results](../results/README.md); the videos are in the GitHub release linked there.

## 6. How each requirement is checked
"Computer" = automatic tests and simulator, without the car. Real car so far: steering, stops (wheels in the air) and camera, see [results](../results/README.md). It drove whole laps by itself on 26 and 27 December 2026. Best runs: pink course track, driven at home, about 47 s and 40 s with the frozen controller; at the university 14 laps in five one-minute runs with the general controller. All runs: [results](../results/README.md).

| Requirement | Checked by | Status |
|---|---|---|
| FR-1, 3, 4, 7, 7a | `test_drive.py`, `check_recording.py` | OK on the computer and with the car camera |
| FR-2, 2a, 2b | `evaluate_lane.py` ([how to get the videos](../videos/README.md)), `test_detection.py` | white board 94%, dark mat 75% (not good enough); pictures without a track: 20 of 24 correct, in 4 a line was reported by mistake |
| FR-5, 6 | `test_car_link.py`, `test_lane.py` | OK with a pretend car, and on the real car in our runs |
| FR-8, 11, 11a, 12 | `simulator.py`, `test_benchmark.py`, `test_config.py` | OK, with measured car numbers (car width, wheelbase, motor, line width and the camera focal value are still estimated) |
| FR-9 to 9c, 10 | `test_web_app.py`, and used in a phone-size browser | OK with a pretend car. Real phone over USB: simulator and live camera work (27 December). START, STOP and lost phone (cable pulled out) with the real car: passed on 27 December, wheels in the air, stopping time not measured. A 60 s race on the mat from the phone ran and stopped by itself, but reached only about 90% of a lap. A full lap started from the phone was **not reached** |
| FR-11b | `test_hardware_tools.py` | OK with a pretend car, and used on the real car |
| FR-13 | race command with a recorded video and a pretend car | OK: five one-minute runs of the real car stopped by themselves after 60 s (general controller, 27 December) |
| FR-14 | `test_path_controller.py`, simulator, five one-minute runs at the university | OK, weak point: U-turns tighter than about 12 cm radius |
| NFR-1, 2, 7 | recorded videos played as a live camera, 0, 1 and 3 phones watching | newest picture to command: 95% under 30 ms, 25 pictures/s on our development computer; WiFi and camera delay not included |
| NFR-3 | `test_car_link.py`, `test_web_app.py` | OK with a pretend car. Real car, wheels in the air, from the laptop: passed on 24 and 25 December. From the phone on 27 December, wheels in the air: STOP, cable pulled out and car WiFi lost all stopped the wheels; the 3 s limit was not timed |
| NFR-4 | installed and tested with Python 3.12 on Linux and Windows | OK |
| NFR-5 (our own goal, not from the assignment) | real runs | time: 5 of 5 one-minute runs had at least 2 laps, each under 60 s. Lane: judged from outside only on the pink course track (recorded at home) with the frozen settings: one lap with no crossing seen (142716), one lap unclear (141159) |

See [TESTING_STRATEGY.md](TESTING_STRATEGY.md) for the whole plan.

## 7. Answered questions
- Answered: a phone cannot join the car's WiFi together with the laptop; USB tethering works.
- Answered: the motor starts at throttle byte 144-150; about 20 cm/s at speed 40%.
