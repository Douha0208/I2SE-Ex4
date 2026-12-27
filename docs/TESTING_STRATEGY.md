# Testing strategy

Assignment task 8. Idea: test every part alone first, then together, and use the real car last, because it is
the slowest and most dangerous test. **A result only counts for the level where it was measured.**

| Level | Question | How | Status |
|---|---|---|---|
| 1. Parts | Does each part do its job, also when something goes wrong? | `python -m unittest discover -s tests` | automatic, Linux and Windows |
| 2. Real videos | Is it the **right** line? | `evaluate_lane.py`: 84 hand-labelled frames + 24 without a track | done, see README |
| 3. Simulator | Does it stay on the road, for many settings and a worse car? | `benchmark.py`, `train.py` | done with guessed car numbers; repeat after measuring |
| 4. Computer without a car | Does the whole program work, live camera and phone included? | pretend car in the tests, `fake_car.py` | done, Linux and Windows |
| 5. Car, wheels in the air | Does it steer the right way and **stop**? | [checklist](WINDOWS_HARDWARE_TEST.md), parts C-D | passed on 24 December 2026 (Windows laptop), see [HANDOFF_24DEC.md](HANDOFF_24DEC.md) |
| 6. Car on the floor | Speed, turning circle, delay | checklist, part E | **waiting for the team** |
| 7. Track | One lap in 60 s, no wheel outside | [HANDOFF.md](HANDOFF.md) | one full lap on 26 December 2026, about a minute, **but it left the lane in the U-turns** |

We go to the next level only when the one before is OK.

## What the automatic tests cover
| File | Checks |
|---|---|
| `test_lane.py`, `test_detection.py` | both track styles, bends, one missing dash, blur, light, shoes, a second road, "no line" stays "no line", braking when the line is lost |
| `test_car_link.py` | packets, old commands, frozen or crashed program, network errors: the car stops and never starts again alone |
| `test_drive.py` | complete run with recording; row N = frame N; 1080p; frozen camera |
| `test_hardware_tools.py` | the measuring programs against a pretend car with a **known** delay |
| `test_web_app.py` | the phone: start, STOP, phone lost, wrong PIN, second start, saving, downloads |
| `test_benchmark.py` | the benchmark is repeatable, sees a bad controller, and training never sees the test track |
| `test_config.py` | senseless settings are refused |

## Rules
- **Tuning and testing are separate.** Detection: three videos for tuning, four only for the final score. Control: four races for
  training, six others for the decision.
- **Every bug gets a test** that fails without the repair.
- **Record everything**, also failures. `review_run.py` writes the result of every real run next to its videos.
- **Change one thing**, then test again.
- **No invented numbers.** `python src/config.py` lists every value that is still a guess.

## When a real run fails: which part was it?
Open `overlay.mp4` and `controls.csv` at that moment.

| You see | Part |
|---|---|
| Yellow line is wrong or missing | detection: add this video to the labelled frames, then repair |
| Yellow line is right, the wheel command is wrong | controller |
| Command is right, the car does something else | car or its settings: center, throttle, battery, turning circle |
| The car reacts too late | delay: drive slower |
| `TRIPPED` | camera or WiFi |

## When are we done?
| Requirement | Goal | Now |
|---|---|---|
| Right line on the white board, frames not used for tuning | at least 95% | 97% (35 of 36) |
| Right line on the dark mat, frames not used for tuning | at least 95% | 67% (8 of 12): **not reached** |
| Simulator | 3 laps in 60 s, never off | 4 laps on both tracks |
| Emergency stop, sent after pressing STOP | under 0.5 s | under 0.4 s with the pretend car; real car **not measured** |
| Real track | 1 lap under 60 s, in at least 4 of 5 tries | **not tested** |
