> **Historical note, not current documentation.** Written during the project and kept as a record. For the submitted system read the [README](../../README.md).

# Final submission checklist

Based on the official assignment document. State: 27 December 2026.
`[x]` = done and checked. `[ ]` = **pending**. Tick a physical test only after it was really done.

## A. Mandatory: what the assignment asks for

### The race
- [ ] **One full lap under 1 minute, in the lane, on the given track.** This is the minimum to pass.
  So far only on our own practice mat: about 47 s and about 40 s, no clear crossing (in the first one a rear wheel may touch the inner line).
- [ ] **A real demo that works in class** (requirement 1).
- [x] The computer drives alone, no human in the loop.
- [x] The goal is as many laps as possible in 1 minute: `./go.sh race` drives exactly 60 s. Tested with a recorded video and a pretend car;
  with the real car **pending**.

### Before getting a car
- [x] Middle line in yellow, wheel and speed on an FPV video, in real time.
- [x] A simulator for an FPV car, driven by the same control code.

### Simple for every student
- [x] Simple web app for the smartphone (requirement 2). On a real phone over USB: live camera and simulator work.
- [x] Start and stop the **real car** from the phone, wheels in the air (see B).
- [x] A 60-second race on our mat, started from the phone: drove alone and stopped by itself.
- [ ] A **full lap** started from the phone: **pending** (first try: about 90% of a lap, slow car).
- [x] KISS: short commands, and a [README](../../README.md) for beginners.

### The 11 tasks
| # | Task | State | Where |
|---|---|---|---|
| 1 | Repository, problem and scope in the README | done | [README](../../README.md) |
| 2 | SRS | done | [SRS.md](../SRS.md) |
| 3 | Short review of simulators | done | [SIMULATION_REVIEW.md](../SIMULATION_REVIEW.md) |
| 4 | Simulator as close as possible to the real car | done | `src/simulator.py`; what is measured and what is estimated is in the review |
| 5 | Control loop in the simulator | done | same controller as on the car |
| 6 | Overlay: lane center, wheel, speed | done | `src/process_video.py`; the dark mat is not reliable (9 of 12 pictures right) |
| 7 | Training and benchmark, simulator and real videos | done | [README](../../README.md#simulator-training-and-benchmark) |
| 8 | Testing strategy | done | [TESTING_STRATEGY.md](../TESTING_STRATEGY.md) |
| 9 | Set of races: original, overlay, CSV with time, frame, wheel, speed at the video's frame rate | recorded and checked, 11 long runs; **giving the videos to the staff is pending** | [results](../../results/README.md) |
| 10 | Well-recorded demo in class | **pending** | [DEMO_CHECKLIST.md](DEMO_CHECKLIST.md) |
| 11 | Conclusion with a short description of the results | written; **add the class result** | [README](../../README.md#conclusion) |

## B. Safety: before the phone may drive the real car
The assignment does not list these tests. They are our own rule ([SRS](../SRS.md), FR-9 and FR-9b). Wheels in the air:
Done on 27 December 2026, seen by the team, one recorded run each. **The stopping times were not measured.**
- [x] STOP on the phone: the wheels stopped.
- [x] USB cable pulled out: the wheels stopped.
- [x] Laptop disconnected from the car's WiFi: the wheels stopped.
- [x] After that: one race on the track started from the phone (about 90% of a lap).

If the phone race does not work in class: race with `./go.sh race`, show the live camera and the simulator on the phone, and say openly what is not tested.

## C. To hand in
The assignment document does not say how to hand in, so check Moodle.
- [ ] Exact hour of the demo, and where to send the link.
- [ ] The repository is private: the course staff must get access, or it must be made public. Look at the private pictures first (section E).
- [ ] Full names of both team members in the README.
- [ ] Real class result in the README and in [results](../../results/README.md).
- [ ] Merge `race-pink-track` into `main` after the tests; **the default page on GitHub still shows the old `main`.**
- [ ] After the merge: a fresh clone, `./go.sh test`, and all links work.

## D. Optional: more reliability, not required
In this order, if there is time:
- [ ] Repeat the phone STOP two more times and time it.
- [ ] 3 more laps with the frozen settings (our own goal: 4 good laps of 5).
- [ ] Look at the race board with `./go.sh look 40` before the first drive.
- [ ] A stopwatch time next to the time from the CSV.
- [ ] Lap time of a human driver, to compare (recommended in class).
- [x] Demo video under 1 minute as a backup (recommended in class): [demo](../../demo/02_Autonomous_Race.mp4).
- [x] Simulator with 8% ruined pictures (recommended in class).
- [ ] Better result on the dark mat; only after the demo, because it would change the frozen program.

Not planned: reverse (the assignment says it is not needed), reinforcement learning, faster driving.

## E. Privacy
- [x] Demo video: room blurred, no sound, 20 pictures looked at, no person recognizable.
- [x] No race video is in Git. `original.mp4`, `overlay.mp4` and `phone.mp4` stay on our computer.
- [ ] Before giving away any race video: look at it, or agree with the people who are in it.
- [x] `docs/images/start_camera_view.jpg`: the room is blurred since 28 December.
- [x] The release `track-recordings-26dec` was checked for people on 28 December. Its videos are now blurred copies without sound.
