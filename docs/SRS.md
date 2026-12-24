# Software Requirements Specification (SRS)
**Project:** Ex4 – The Amazing Race: autonomous FPV RC car  **Version:** 0.1 (draft)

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
| Middle line | Center of the lane, midway between left and right lane edges |
| Wheel % | Steering command, 0 = full left, 50 = straight, 100 = full right |
| Speed % | Throttle command, 0 = stop, 100 = max forward (no reverse) |
| Lap | One full loop of the track |
| Off-track | Any wheel of the car outside the lane |

## 2. Overall description
### 2.1 Product perspective
```
 RC car camera --RTSP video--> [Laptop: detect lane -> controller] --UDP commands--> RC car
                                        |
                                web app (phone): start / stop / live overlay / lap counter
```
### 2.2 Users
Students (not only CS) running a race – the system must be simple to install and use (KISS).

### 2.3 Operating environment
- Laptop with Python 3.10+, OpenCV; connected to the car's WiFi.
- Car: Tech FPV car, video `rtsp://172.16.11.1/live/ch00_1`, control UDP `172.16.11.1:23458`.
- Smartphone browser on the same network for the web app.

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
| FR-9 | Web app (phone): start, emergency stop, live overlay, lap timer. | Must |
| FR-10 | Count laps and lap times (manual button in web app, automatic later). | Should |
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

## 5. Acceptance criteria
1. On a course FPV video, the overlay shows a correct yellow middle line in ≥ 95% of hand-labelled
   frames that were not used for tuning (`evaluate_lane.py --split validation`).
   Status: white board 97% (35/36) - met; dark mat 67% (8/12) - **not met yet**.
2. In the simulation, the car finishes ≥ 3 laps with no off-track event.
3. On the real track: one full lap < 1 minute, autonomous, staying in the lane (minimum pass).
4. All race artifacts (videos + CSV) are stored and linked in the README.

## 6. Open questions
- Which track is used in the race: white board or dark mat?
- Real mapping of throttle bytes to speed – measure on the car (raised off the ground first).
