# Software architecture

How the program is built, how it finds the line and how it steers. Requirements: [SRS.md](SRS.md). Tests: [TESTING_STRATEGY.md](TESTING_STRATEGY.md).

## 1. Overview
```mermaid
flowchart LR
    CAR[RC car] -- "RTSP video, 25 fps" --> CAM[Camera thread<br/>keeps the newest frame]
    SIM[simulator.py<br/>virtual car] -- frame --> DET
    VID[recorded video] -- frame --> DET
    CAM --> DET[LaneDetector<br/>lane.py]
    DET -- "middle line" --> CTRL[Controller<br/>lane.py or path_controller.py]
    CTRL -- "wheel %, speed %" --> WD[Watchdog process<br/>car_link.py]
    WD -- "UDP, 20 per second" --> CAR
    CTRL -- "wheel %, speed %" --> SIM
    CTRL --> REC[recorder.py<br/>original, overlay, CSV]
    WEB[Phone browser] <--> APP[web_app.py]
    APP -- "start / STOP" --> CTRL
```
It is a feedback loop: every command changes what the next picture shows. No route, turn order or time is stored anywhere.

| Module | Responsibility | Does not know about |
|---|---|---|
| `lane.py` | picture -> middle line; frozen controller; overlay drawing | where the picture comes from |
| `path_controller.py` | general controller: middle line -> wheel %, speed % | camera, network |
| `drive_car.py` | the live loop: newest frame, detect, control, send, record | how the line is found |
| `car_link.py` | separate process: UDP packets, watchdog, stop | the picture |
| `simulator.py` | virtual car, camera picture, referee (laps, approximate check of the lane) | which controller drives |
| `recorder.py`, `check_recording.py` | two videos and a CSV that match frame by frame | driving |
| `web_app.py`, `web_page.html` | phone page: start, STOP, live picture, results | steering |
| `config.py` | reads and checks the settings; every value has a source (`measured`, `estimated`, `starter`, `chosen`) | - |

The same detector and controller run on the real car, in the simulator and on recorded video.

## 2. Finding the middle line (`LaneDetector`)
1. **Mask.** Pixels that are clearly darker (white and pink boards) or lighter (dark mat) than the mat right around them, so shadows matter little.
   On a colored board, grey floor is not counted as board.
2. **Shapes.** Long shapes are side lines (blue dots in the overlay). Small shapes with mat on all sides may be dashes.
3. **Floor view.** The possible dashes are placed on the flat floor with a simple perspective (camera height and horizon are settings).
   There real dashes have about equal size and distance and point along the line.
4. **Best row.** The best row of dashes that starts near the car is the middle line. One missing dash is allowed. If there is no good row the
   answer is "not seen"; the program does not guess.

## 3. Two controllers
Both read the same middle line. The settings file chooses the controller.

| | Frozen controller | General controller |
|---|---|---|
| Start with | `./go.sh race` | `./go.sh general 30` |
| Settings | `config.json` | `config_general.json` |
| Code | `Controller` in `lane.py` (Git tag `race-frozen-27dec`) | `PathController` in `path_controller.py` |
| Made for | the pink course track with its two very tight U-turns | tracks we have not seen before |
| Method | steer toward a point ahead in the picture, plus special rules for tight U-turns | pure pursuit on the floor in centimetres |
| Real result | pink course track, driven at home: laps of about 47 s and 40 s | at the university, pink course track and two other boards: 14 laps in five one-minute runs |

**General controller, step by step**
1. Put the dashes on the floor in centimetres and join them with the part already passed. A dash that leaves the picture still counts.
2. Move the car forward in the calculation by the commands that are still on their way. A command needs about 0.25 s until the camera shows its effect.
3. Choose a point on the line about 11.5 cm ahead, a little farther at higher speed. Steer on the circle through the car and that point.
   The wheel value comes from the car's measured turning circles, which differ to the left and to the right.
4. Speed follows the curvature ahead: slow before a bend, faster after it, never above the limit given in the command.

## 4. Safety
| What happens | Reaction |
|---|---|
| SPACE, Q or Ctrl+C, STOP on the phone, or the time is up | the stop command is sent 10 times |
| No new frame or command for 0.3 s, or a UDP error | stop; drive on when it is fine again |
| The same for 1 s | stop for good; a person must start again |
| The driving program freezes or crashes | the watchdog is a separate process and still sends stop |
| Line not seen, frozen controller | brake from the first frame and turn the wheel back toward straight; full stop after 10 frames. In a real bend it holds the turn and drives slowly, for at most 5 s |
| Line not seen, general controller | continue slowly on the remembered line; stop after 10 frames, in a bend after 5 s at the latest. Details of both: [SRS 3.1](SRS.md#31-what-each-controller-does-when-the-line-is-not-seen-fr-6) |
| Car beside a colored mat | stop. **A white board has no such stop**, so a person stands next to the car |
| The phone is gone for 3 s during a phone run | stop |
| WiFi is down | no command can reach the car. In our tests with the wheels in the air the car stopped by itself; the time was not measured |

## 5. Car interface
From the course starter code ([naomital/my-car-control](https://github.com/naomital/my-car-control/tree/master)): video
`rtsp://172.16.11.1/live/ch00_1`, commands to UDP `172.16.11.1:23458`. A packet has 16 bytes: steering in byte 9, throttle in byte 10,
XOR check in byte 14; `0x80` means center or stop.

## 6. What we measured on our car
| What | Value | How |
|---|---|---|
| Straight steering value | 110 (not 128) | wheels in the air and short drives |
| Throttle value where it starts to move | about 144-150 | wheels in the air |
| Turning circle, full steering | right 24 cm; left 40 cm (tape), 28-40 cm (recordings) | tape measure and recordings |
| Camera height | 3 cm | ruler |
| Delay, command to picture | about 0.55 s; about 0.25 s with `FAST_VIDEO=1` | wheel-shake test; four recordings |
| Speed at 100% | 50 cm/s (first test); 38-42 cm/s in later recordings, about 25 with a weak battery | tape measure; recordings |
| Distance from dash to dash | 5.8 cm on the pink course track | ruler |

Car width (2.5 cm), wheelbase (3 cm) and motor reaction (0.3 s) are estimates.

**The camera focal value is an estimate too.** `controller.focal` = 0.47 is the focal length divided by the picture width. It means a view about
94 degrees wide (2 x atan(0.5 / 0.47)). We did not calibrate the lens and did not measure this number on our car; the program marks it
`estimated`. It is used to calculate how far **ahead** a dash is on the floor, and to draw the simulator's picture. If the real lens is different, all
forward distances in centimetres are wrong by the same factor, and the bends the controller calculates are wrong too. We used the same value in all real runs.
Lens distortion is not modelled. The guided check for measuring it is in [WINDOWS_HARDWARE_TEST.md](WINDOWS_HARDWARE_TEST.md).
