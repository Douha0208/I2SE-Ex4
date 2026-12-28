# Technical review: which simulator?

Assignment tasks 3 and 4. Question: which simulator helps us most to drive **this** mini car on **this** track?
We read the official pages of the simulators (24 December 2026). We did **not** install or measure the other simulators.

## What we need
1. A **front camera picture** like our real video: camera 3 cm high (measured on 25 December), a board with a dashed middle line, 848×478.
2. **Closed loop**: our wheel and speed commands move the car, and the next picture shows it.
3. The simulator knows the true position: laps, leaving the road, repeatable tests.
4. Car, delay and track can be set to **our measurements**.
5. Runs on a normal student laptop with Windows, easy to install, and without a screen for fast training.

## Candidates
| Simulator | What it is | Good for us | Problem for us |
|---|---|---|---|
| **Donkey Car** (gym-donkeycar) [1][2] | Unity simulator of a small RC car, ready programs for Windows, Mac and Linux, Python interface | Closest existing one: small car, front camera, race tracks, still updated (release 25.10.06) | Its own tracks and car. Our board with our proportions would need a new Unity scene, and we would still have to add our delay and steering |
| **CARLA** [3][4] | Realistic simulator of full-size cars in cities | Very good pictures, sensors, weather | 8 GB graphics memory recommended and 20 GB disk (new version: 225 GB). Streets and full-size cars, not a toy on a board |
| **Gazebo** [5] | General robot simulator, often used with ROS | Good physics, cameras, own models possible | Much to learn. On Windows, server and window must still be started separately. We would build the car and the track ourselves anyway |
| **Gymnasium CarRacing** [6] | Small racing game for reinforcement learning | Two-line install, random tracks, a known benchmark | The picture is **from above**, 96×96. Our lane detection needs the view from the car |
| **Gym-Duckietown** [7] | Small robots on lane-marked roads, camera view | Idea and size are close to ours | Its own documentation calls it obsolete |
| **AWS DeepRacer** [8] | Race car and training service of Amazon | Same kind of task | Made for the DeepRacer car and Amazon's cloud; the FAQ says the service does not support training on the own computer |
| **Our own** (`src/simulator.py`) | About 300 lines of Python with OpenCV and numpy | Same picture, same commands, same controller code as the real car; every number is in `config.json`; no extra installation | Simple physics, simple light, only our own tests prove it, results cannot be compared with other teams |

## Decision
**We built our own small simulator.** The hard part of this project is seeing *this* line with *this* camera and driving with
*this* delay. In our own simulator these are a few numbers; in the others they are a new project. **Donkey Car is the second
choice**, and the best one if better physics or a comparison with other teams becomes important.

What we pay for it: no ready-made proof that it is realistic. So we check it like this:
- **Picture:** road, dashes and lines have the same proportions to the camera height as in the course videos.
- **Same code:** the simulator only makes pictures and moves the car. Detection and control are the files used on the real car.
- **Pessimistic tests:** `benchmark.py` also drives a car that is worse than expected (more delay, weak steering, bad start).

## Our simulator and the real car: known differences
| Subject | In the simulator | Real car | What we do |
|---|---|---|---|
| Speed, turning circle | the measured numbers: 50 cm/s at 100%, circles 40 cm left, 24 cm right | the same, but it changes with the battery | done on 25 December |
| Car width, wheelbase, motor | estimates in `config.json` (2.5 cm, 3 cm, 0.3 s) | body about 3.2 cm wide in a ruler photo | the referee is a bit too kind to the car; read "too close" as a warning |
| Camera focal value | 0.47 of the picture width (about 94 degrees wide), an **estimate**; no lens distortion | not measured | the detection uses the same number, so the simulator **cannot show** an error in it |
| Delay | 0.56 s, always the same | median 0.55-0.57 s; about 0.28-0.38 s with `FAST_VIDEO=1`; changes with the WiFi | the benchmark also tests +80 ms |
| Steering | exact, with different circles left and right | toy steering, coarse | measured circles; coarseness is not modelled |
| Track size | loops on a 3 × 2 m mat | boards of about 1 × 0.7 m were mentioned in class, ours is 1 x 0.7 m with **tighter U-turns** | `tape_oval` has a similar lap length; the tight U-turns are checked with `tools/u_turn_sim.py` |
| Grip, bumps, battery | none | wheels slip, the battery gets weak | only real tests can show it |
| Light and room | even light, empty room | shadows, shoes, reflections | tested on the real course videos instead (`evaluate_lane.py`, [how to get them](../videos/README.md)) |
| Pictures | light blur and noise, no missing pictures | strong blur, gaps in the stream | tested separately with blur, darkness, a frozen camera, and races with 8% ruined pictures |

### How the simulator checks the lane
The check is **approximate**. The simulated car is one point with a direction. In every picture the simulator takes the distance of this point from the
middle line and compares it with one fixed limit: half the road minus half the car width, 5.9 - 1.25 = **4.65 cm**. Farther away counts as "off the road".
- The four wheels are **not** calculated one by one. Car length, the angle of the car to the road and the wheels cutting a corner are ignored.
  In a tight bend a real wheel can touch the line although the simulator says "on the road".
- The car width is an estimate. With the 3.2 cm of the ruler photo the limit would be 4.3 cm.
- The limit is the middle of the painted side line; its width is ignored.

So "never off the road" means: the car's middle stayed inside this limit. It does not prove that every wheel stayed in the lane.

**So a good lap in the simulator is no proof of a good lap on the real track.** We saw it ourselves: the first settings had 10 of 10 safe
races with guessed car numbers and failed in the first real bends, because the simulated car turned about 4 times tighter than the real
one. After we put in the measured circles and delay, the frozen race settings are safe in 6 of 10 benchmark races (speed cap 50%), and
the same settings drove two laps in a row on the real pink course track (at home). The general controller was then developed in the simulator with the newer measured
numbers in `config_general.json` (38 cm/s, delay 7 frames) and drove 14 laps in five minutes on university boards it had not seen. The simulator was good for finding problems and comparing settings; the last
tuning came from real recordings.

## Sources
1. Donkey Car, simulator guide: https://docs.donkeycar.com/guide/deep_learning/simulator/
2. gym-donkeycar releases: https://github.com/tawnkramer/gym-donkeycar/releases
3. CARLA quick start: https://carla.readthedocs.io/en/latest/start_quickstart/
4. CARLA (Unreal Engine 5) quick start: https://carla-ue5.readthedocs.io/en/latest/start_quickstart/
5. Gazebo Sim README: https://github.com/gazebosim/gz-sim
6. Gymnasium, Car Racing: https://gymnasium.farama.org/environments/box2d/car_racing/
7. Duckietown manual, Gym simulator (legacy): https://docs.duckietown.com/ente/duckietown-manual/70-developer-manual/simulation/gym-simulation-in-duckietown.html
8. AWS DeepRacer FAQ: https://aws.amazon.com/deepracer/faqs/
