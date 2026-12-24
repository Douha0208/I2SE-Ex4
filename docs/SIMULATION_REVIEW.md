# Technical review: which simulator?

Assignment tasks 3 and 4. Question: which simulator helps us most to drive **this** mini car on **this** track?
We read the official pages of the simulators (24 December 2026). We did **not** install or measure the other simulators.

## What we need
1. A **front camera picture** like our real video: camera 5 cm high (our guess), a board with a dashed middle line, 848×478.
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
| Car size, speed, turning circle, motor | guesses in `config.json` | not measured yet | measure (`hw_check.py`, `calibrate.py`), then train again |
| Delay | 80 ms, always the same | not measured yet, changes with the WiFi | measure; the benchmark also tests +80 ms |
| Steering | exact and equal on both sides | toy steering, often coarse and different left/right | the weaker side is used; not modelled further |
| Track size | loops on a 3 × 2 m mat | boards of about 1 × 0.7 m were mentioned in class, so probably **tighter bends** | measure the board and add its shape to `TRACKS` before trusting lap times |
| Grip, bumps, battery | none | wheels slip, the battery gets weak | only real tests can show it |
| Light and room | even light, empty room | shadows, shoes, reflections | tested on the real course videos instead (`evaluate_lane.py`) |
| Pictures | light blur and noise, no missing pictures | strong blur, gaps in the stream | tested separately with blur, darkness and a frozen camera |

**So a good lap in the simulator is no proof of a good lap on the real track.**

## Sources
1. Donkey Car, simulator guide: https://docs.donkeycar.com/guide/deep_learning/simulator/
2. gym-donkeycar releases: https://github.com/tawnkramer/gym-donkeycar/releases
3. CARLA quick start: https://carla.readthedocs.io/en/latest/start_quickstart/
4. CARLA (Unreal Engine 5) quick start: https://carla-ue5.readthedocs.io/en/latest/start_quickstart/
5. Gazebo Sim README: https://github.com/gazebosim/gz-sim
6. Gymnasium, Car Racing: https://gymnasium.farama.org/environments/box2d/car_racing/
7. Duckietown manual, Gym simulator (legacy): https://docs.duckietown.com/ente/duckietown-manual/70-developer-manual/simulation/gym-simulation-in-duckietown.html
8. AWS DeepRacer FAQ: https://aws.amazon.com/deepracer/faqs/
