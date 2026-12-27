# Software Requirements Specification (SRS)
**Project:** Ex4 – The Amazing Race: autonomous FPV RC car  **Version:** 0.9 (matches the program; physical results are still missing)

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
- Smartphone browser on the same network for the web app (`web_app.py` on the laptop); no internet needed.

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
| FR-12 | Tune parameters (thresholds, gains, speeds) from a config, no code change. | Should |

## 4. Non-functional requirements
| ID | Requirement |
|----|-------------|
| NFR-1 | Latency: frame-in to command-out ≤ 100 ms on a regular laptop. |
| NFR-2 | Processing ≥ 15 FPS. |
| NFR-3 | Safety: emergency stop from keyboard and web app; a separate watchdog stops the car when frames or commands are older than 0.3 s, or the program crashes; after 1 s it does not start again without a person. If the WiFi is down only the car itself can stop (to be tested). |
| NFR-4 | Usability: install with one `pip install -r requirements.txt`; run with one command. |
| NFR-5 | Reliability: one full lap < 60 s without leaving the lane in ≥ 4/5 attempts. |
| NFR-6 | Maintainability: small modules (detection / control / I/O), documented settings. |
| NFR-7 | The phone must not slow down the driving: pictures are made outside the control loop. |

## 5. Acceptance criteria
1. On a course FPV video, the overlay shows a correct yellow middle line in ≥ 95% of hand-labelled
   frames that were not used for tuning (`evaluate_lane.py --split validation`).
   Status: white board 97% (35/36) - met; dark mat 67% (8/12) - **not met yet**.
2. In the simulation, the car finishes ≥ 3 laps with no off-track event.
3. On the real track: one full lap < 1 minute, autonomous, staying in the lane (minimum pass).
4. All race artifacts (videos + CSV) are stored and linked in the README.

## 6. How each requirement is checked
"Computer" = automatic tests and simulator, without the car. Real car so far: steering, stops (wheels in the air) and camera, see [HANDOFF.md](HANDOFF.md). It drove one full lap by itself on 26 December 2026, but left the lane in the U-turns.

| Requirement | Checked by | Status |
|---|---|---|
| FR-1, 3, 4, 7, 7a | `test_drive.py`, `check_recording.py` | OK on the computer; car camera open |
| FR-2, 2a, 2b | `evaluate_lane.py`, `test_detection.py` | white board OK, dark mat not good enough |
| FR-5, 6 | `test_car_link.py`, `test_lane.py` | OK with a pretend car |
| FR-8, 11, 11a, 12 | `simulator.py`, `test_benchmark.py`, `test_config.py` | OK, but with guessed car numbers |
| FR-9 to 9c, 10 | `test_web_app.py`, and used in a phone-size browser | OK with a pretend car; real phone and car WiFi open |
| FR-11b | `test_hardware_tools.py` | OK with a pretend car |
| NFR-1, 2, 7 | recorded videos played as a live camera, 0, 1 and 3 phones watching | newest picture to command: 95% under 30 ms, 25 pictures/s on our development computer; WiFi and camera delay not included |
| NFR-3 | `test_car_link.py`, `test_web_app.py` | OK with a pretend car; must be repeated with the real car |
| NFR-4 | installed and tested with Python 3.12 on Linux and Windows | OK |
| NFR-5 | [TRACK_DAY.md](TRACK_DAY.md) | **not tested** |

See [TESTING_STRATEGY.md](TESTING_STRATEGY.md) for the whole plan.

## 7. Open questions
- Which track is used in the race? (24 December 2026: tested on a pink board with black lines, style `white`)
- Can a phone reach the laptop inside the car's WiFi? (otherwise USB tethering, see [PHONE_APP.md](PHONE_APP.md))
- Real mapping of throttle bytes to speed – measure on the car (raised off the ground first).
