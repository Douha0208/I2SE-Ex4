> **Historical note, not current documentation.** Written during the project and kept as a record. For the submitted system read the [README](../../README.md).

# Live demo checklist, Monday 28 December 2026

Building 58, floor 3. **Check the exact hour on Moodle.**

## Tonight
- [ ] Car, laptop and phone **fully** charged; our slow race was about 30 minutes after an empty battery. Do not test with a weak battery: the car gets slow or stops.
- [ ] `git status` clean, `./go.sh test` all OK. **No changes to the driving after that.**
- [ ] Demo video on the laptop **and** on a USB stick: `docs/demo_video.mp4`.
- [ ] Both team members can explain the page "What we say" below.

## Bring
Car, car charger and cable, laptop charger, phone, **USB data cable**, a second phone for filming, our pink mat, USB stick, tape.

## Set up (10 minutes)
1. Car on, laptop on `WL_FPV_CAR_...`.
2. `./go.sh check` must say that the camera port answers.
3. **Wheels in the air:** `./go.sh stops`. SPACE must stop the wheels. If it does not: **do not drive.**
4. Ask: which board, which direction, how many tries? **Our car needs the U-turns to go to the right.** If a tight U-turn goes left, ask for the other
   direction or another board; the lecturer said a board that is not possible can be changed.
5. Look at the light: no strong window or lamp reflection on the board.

## New board: look first
```bash
./go.sh look 40
```
Push the car by hand once around. The **yellow line must lie on the dashes everywhere**.
- **Keep the car moving.** If the picture stands still for about 1.5 s the program ends ("car stuck?"). That is normal; start it again.
- **A white board has no "not on the mat" stop**; that stop works only on a colored mat. So one person always keeps a finger on SPACE.
- Compare the board with our mat: lane from the middle line to the side line (ours 5.9 cm), and the tightest U-turn (our car needs a circle of
  24 cm to the right, 40 cm to the left). On a narrower lane the wheels may touch a line, because the car moves outward before a U-turn.
- The car stops at "not on the mat", or the line jumps: note where, and move the board out of the reflection.
- The line is not found at all, and the dashes are much closer together or farther apart than on our mat (5.8 cm from the start of one dash to
  the start of the next)? Only then tell the program the new distance D in cm. **We have not tried this on the car**, so look again before driving:
```bash
cp config.json config_frozen.json
```
```bash
./go.sh set controller.dash_step X measured
```
```bash
./go.sh set controller.step_cm D measured
```
  X = 1.7 * D / 5.8 (example: D = 7 cm gives X = 2.05). Back to our settings: `cp config_frozen.json config.json`.

## The race
1. Car on a dash, pointing along it. A person next to the car, a second one films from above, without a break, from start to end.
2. Start:
```bash
./go.sh race
```
3. Click the camera window at once. **ENTER** each time the car crosses the start line. **SPACE** only in an emergency.
4. After 60 s it stops by itself. Write down what you **saw**:
```bash
./go.sh review --laps 1 --off 0 --note "race board 1"
```

## The phone (required)
Open the page over USB ([PHONE_APP.md](../PHONE_APP.md)). Show: Look only with the live line, then the simulator. The phone's
stops passed with the wheels in the air (27 December). DRIVE from the phone in class only if a full lap from the phone worked before. Set the highest speed to **50**.

## If something fails
| Problem | Do |
|---|---|
| `NOT ON THE CAR WIFI` | connect again; the car's WiFi accepts one device, so take the phone off it |
| `TRIPPED` | car off and on, connect again, start again |
| Car drives slowly or stops in bends | charge the battery |
| Car leaves the lane | SPACE, same start place, try again. **Do not change settings in the queue** |
| Phone page does not open | go on with the laptop; show the page later |
| No lap works | show `docs/demo_video.mp4`, the overlay of the try, and say what went wrong |

## What we say (2 minutes)
1. **Problem:** one lap in a minute, only from the camera, nobody steers.
2. **How:** camera, find the dashed line, pick a point ahead, wheel and speed, send it 20 times a second. A separate process stops the car if anything hangs.
3. **Trained and tested:** simulator with measured car numbers, benchmark of 10 races, labelled real pictures, 103 tests, every run recorded.
4. **Result:** on our mat about 47 s and 40 s with the same settings, no clear line crossing. Before that, 6 laps that left the lane, and what we changed.
5. **Limits:** half a second of delay, wide left turns, the dark mat.

**Be ready for a small change:** all numbers are in `config.json`; the steering is `Controller.update` in `src/lane.py`; the line is `LaneDetector.detect`.

## Afterwards
- [ ] Copy `output/` and the outside videos to the USB stick.
- [ ] Write the real result into the README and `results/README.md`.
