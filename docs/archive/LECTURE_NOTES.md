> **Historical note, not current documentation.** Written during the project and kept as a record. For the submitted system read the [README](../../README.md).

# Ex4: what the lecturer said in class (Oct 28 to Dec 20, 2026), checked against this project

**Official requirements** are only the 11 tasks, the pass condition and the phone app in the assignment document; their status is in the
[README](../../README.md#assignment-tasks). The list below also has **recommendations** from class. Official: 1, 5, 6, 8, 9, 14 (a testing strategy), 16 (README, SRS,
results). All others, and the video length, the issues and the 8% bad pictures, are recommendations.

| # | What was said (date) | Status in this project |
|---|---|---|
| 1 | Goal: at least **1 lap per minute without leaving the lane**, and at least as good as when you drive it yourself (6.12, 9.12) | Practice mat, 27.12: two laps in a row with the same settings, about 47 s and 40 s, no clear crossing. Open: a race board; no comparison with a human driver was made |
| 2 | Reverse is **allowed, not required**; recommended to get out of trouble (6.12) | Not used. Car stops when it leaves the mat |
| 3 | Steering gain may differ per side and per speed (6.12, 13.12) | `right_scale`, left boost (`turn_r_left/right`), slow-in-bends |
| 4 | Look at a point on the dashed line (about 1/3 up the picture); steer by how far it is left/right; slow down when the line is not straight (4.11, 11.11) | `lane.py`: aim point + `bend_slow_deg`, `speed_min/max`, `accel/decel` |
| 5 | Before you get a car: a program that takes a **video** and writes an **overlay video** (yellow centre line, wheel 50 = straight, >50 = right, and speed) (11.11, 6.12) | `src/process_video.py`, `./go.sh review` |
| 6 | A **CSV** for every run: time, frame, wheel, speed (optionally the aim point) (11.11) | `controls.csv` in every `output/race_*` |
| 7 | **No magic numbers in code**: every constant in an external, documented config file (11.11) | `config.json` + `./go.sh set` (records the source of each value) |
| 8 | Find or build a **simulator as close to reality as possible** (pink mat is fine), and write a short survey of existing simulators (11.11, 15.11, 9.12) | `src/simulator.py` (measured camera height, turn circles, delay); survey in `docs/SIMULATION_REVIEW.md` |
| 9 | Use the simulator to **train** (reinforcement learning / parameter search) with **speed-up** (13.12, 15.11) | `src/train.py`, `src/benchmark.py` (no-video fast mode) |
| 10 | In the simulator, **spoil ~8% of the pictures** (blurred / black) and make sure it still drives: the car must learn to ignore bad measurements (15.11) | **Added now**: `simulator.py --bad-frames 0.08`, test `BadFramesTest` (still 0 frames off the road) |
| 11 | Use only the **newest frame**; drop stale ones (8.11) | `drive_car.Camera` keeps only the newest frame; watchdog stops on old frames |
| 12 | The video module must work the same on **simulator video and real video** (11.11) | Same `LaneDetector` in `simulator.py`, `drive_car.py` and `process_video.py` |
| 13 | **Separate UI from logic** (28.10, 6.12) | `lane.py` = logic, `web_app.py` / overlay = view |
| 14 | Testing strategy, tests that also run the simulator, acceptance tests when code changes (6.12, 11.11) | `docs/TESTING_STRATEGY.md`, 103 tests (`./go.sh test`) |
| 15 | Work with **GitHub issues / pull requests**, not only commits (6.12, 9.12) | Issues 1 to 3 are open for the items below |
| 16 | Short README with a **demo video (< 1 min)**, SRS, results (4.11, 11.11) | README + `docs/SRS.md` + `docs/demo_video.mp4` (50 s) |
| 17 | Race boards: white (or pink) board up to **A0 (about 1 m x 0.7 m)**, marker lines, dashed middle, a start line; two sides, one easy one harder; too-sharp turns will be widened (6.12, 13.12) | Detector supports white **and** pink boards (`style: white`; the off-mat check only arms on a colored mat) |
| 18 | Dates: rehearsal Sun 27.12, 17:00 to 20:00, final Mon 28.12, building 58, floor 3 (20.12) | Final on Mon 28.12 is the one that counts |
| 18a | Show the car and its overlay side by side as a backup video (class notes) | `docs/demo_video.mp4` |
| 19 | Optional extension: overtake a slow car, stop for pedestrians / crossings, overhead webcam as automatic judge (6.12) | Not done (optional) |

## Open items before the race
1. One full lap under 60 s on a **race board** (done on our own mat).
2. At least 3 more runs with the frozen settings (goal: 4 good laps of 5).
3. A full lap started from the phone; first try about 90% of a lap (its stops passed with the wheels in the air, 27.12).
4. A filmed demo in class.
