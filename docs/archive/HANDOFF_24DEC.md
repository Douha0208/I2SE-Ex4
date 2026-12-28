> **Old page.** The current status is in [HANDOFF.md](HANDOFF.md). This one is kept for the installation, all commands, the phone app and the detailed measurements.

# Handoff to Doha: pink track, 24 December 2026

**At the track now? Do sections 1 to 4 in order.** The rest is background.
Rule for everything: **write down only what you really see or measure.** Missing is fine, invented is not.

| | |
|---|---|
| Branch | `race-pink-track` (= M4 + everything done on 24 December) |
| The car has driven by itself? | **No, not yet** |
| Line found on the real pink track? | **Yes**, see section 6 |
| Stops tested on the real car? | **Yes, wheels in the air, from a Windows laptop.** Repeat them on yours |
| Next | throttle, straight line, first 3 seconds, first lap |

## 1. Install (Ubuntu / WSL, normal internet)
Use a folder in your Linux home, not `/mnt/c`.
```bash
sudo apt update && sudo apt install -y git python3-venv libsm6 libice6 libgl1 libglib2.0-0 libxkbcommon-x11-0 libfontconfig1
```
```bash
git clone -b race-pink-track https://github.com/Douha0208/I2SE-Ex4.git ~/I2SE-Race
```
```bash
cd ~/I2SE-Race && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```
Tests, about 3 minutes, must end with `Ran 71 tests` and `OK`:
```bash
./go.sh test
```
Can a window open, and does SPACE arrive? Click the window, press SPACE. Must say `OK: SPACE arrived`:
```bash
./go.sh window
```
**Without this, SPACE cannot stop the car.** `go.sh` refuses to drive when no window can open.

## 2. Check the connection on your laptop (wheels in the AIR)
All earlier car tests ran on native Windows. **None of this has been tried with the car from WSL yet.**
Car on a box, all four wheels free, one person at the car's switch. Connect **Windows** to the `FPV-...` WiFi (WSL uses it too).
Close VLC and every phone app that uses the car. The chat/AI has no internet meanwhile, unless a phone is connected by USB tethering.

| # | Command | What it checks | Must be |
|---|---|---|---|
| 1 | `./go.sh check` | WiFi, camera port, video for 10 s | `OK: the camera port answers`, about 25 frames per second, 0 gaps over 300 ms (Windows laptop: 25.0, longest gap 79 ms) |
| 2 | `./go.sh steering` | **UDP commands arrive** | front wheels go left, then right |
| 3 | `./go.sh stops` | 5 stops, see below | the first four `OK` |
| 4 | `./go.sh wifilost` | WiFi lost. **Starts without a question**, disconnects by itself | wheels stop by themselves (they did on 24 December) |

`stops`: answer `y` only if the wheels turned **and** stopped within 1 second. Test 4: click the small window, wait until the wheels
turn, press SPACE. Test 5: switch the WiFi off in Windows, or answer `n` and use `./go.sh wifilost`.
**One of the first four fails: do not put the car on the floor.**

**If it does not work in WSL**
| Problem | Try |
|---|---|
| `NOT ON THE CAR WIFI` | connect again; Windows likes to jump back to the university WiFi |
| Port or video fails, but VLC in Windows shows `rtsp://172.16.11.1/live/ch00_1` | WSL network problem. **Do not lose time: use native Windows**, next lines |
| Steering does nothing | same |

**Plan B, native Windows (already works with this car):** install Python 3.12, then in PowerShell:
```powershell
git clone -b race-pink-track https://github.com/Douha0208/I2SE-Ex4.git C:\I2SE-Race
```
```powershell
cd C:\I2SE-Race; py -3.12 -m venv .venv; .venv\Scripts\python -m pip install -r requirements.txt
```

### All commands
| Ubuntu / WSL | Windows PowerShell | Does |
|---|---|---|
| `./go.sh check` | `.\go check` | connection and video |
| `./go.sh window` | - | window and SPACE key |
| `./go.sh steering` / `stops` | `.\go steering` / `stops` | wheels in the air |
| `./go.sh wifilost` | [see below](#wifi-lost-on-windows) | wheels in the air |
| `./go.sh throttle` / `straight` / `delay` | `.\go throttle` / `straight` / `delay` | on the floor |
| `./go.sh look 60` | `.\go look 60` | records, sends nothing |
| `./go.sh drive 60 40` | `.\go drive 60 40` | **drives** 60 s, at most 40% speed, records |
| `./go.sh phone` | `.\go phone` | phone app |
| `./go.sh review --laps 1 --off 0 --note "..."` | `.\go review ...` | result of the last run |
| `./go.sh set NAME VALUE` | `.\go set NAME VALUE` | saves a measured value |
| `./go.sh ready` / `config` / `test` | `.\go ready` / `config` / `test` | what is missing / all values / tests |

**Stop, always:** click the video window and press SPACE, or Ctrl+C in the terminal, or pick the car up.

## 3. Calibrate and drive
Straight part of the track, 1 m free, one person walks beside the car.

**3.1 Throttle, 3 times.** `./go.sh throttle` - Enter, click the small window, press **M** the moment it moves. Take the **largest** number and
run the two printed `./go.sh set ...` lines of that try.

**3.2 Straight, after 3.1.** `./go.sh straight` drives 2 s without steering. It goes left: 2 higher. Goes right: 2 lower. Repeat until straight.
Save it, also if it stays 128:
```bash
./go.sh set car.steering_center 128
```
Write down the distance in cm (this is our only speed measurement).

**3.3 Delay.** Car looks at boxes or books, nobody moves, 1 m free. `./go.sh delay`, then run the printed line.
In our simulator 160 ms was fine; at 240 ms only 30% speed stayed on the road. Above 200 ms: use 30 instead of 40 below.

**3.4 Look once more.** `./go.sh look 60`, push the car by hand around the whole track, **slowly, hand behind the car**. The yellow line must
lie on the dashes, also in the sharpest bend. Wrong anywhere: do not drive there, keep the recording, see 3.6.

**3.5 Drive.** Car on the dashed line, pointing along it. Next line only after the one before went well **twice**:
```bash
./go.sh drive 3 30
```
```bash
./go.sh drive 10 30
```
```bash
./go.sh drive 60 40
```
After **every** run, also bad ones: `./go.sh review --laps 1 --off 0 --note "what happened"`. `--laps` = full laps, `--off` = how often a wheel
left the lane. It must say `recording  valid`.
**A valid lap:** starts and ends at the same mark, under 60 s, nobody touches the car, no wheel leaves the lane.
Lap time is needed: time it with a phone and film every run from the side.
Good? **Collect at least 5 runs**, both directions if possible. Too slow: speed 45, then 50. Never change two things at once.

**3.6 Problems**
| You see | Change (one step, then test again) |
|---|---|
| Does not move, or stops in bends | `./go.sh set controller.speed_min 35`; charge the battery; throttle again |
| Too fast even at 30% | `./go.sh drive 3 20` |
| Cuts bends on the inside | `controller.lookahead` 0.02 lower (now 0.27; not below 0.23) |
| Zigzag | `controller.gain` 0.8, or `lookahead` 0.02 higher (not above 0.30) |
| Leaves the bend on the outside, wheel already at 0% or 100% | drive slower; the turning circle may be too big, measure it: `./go.sh pulse --speed 40 --seconds 4 --wheel 0` and `--wheel 100` |
| Yellow line jumps to an edge line | start exactly on the dashed line; keep shadows, hair and hands away |
| Green point on the line, but the car always drives beside it | `steering_center`, 3.2 |
| `TRIPPED` | safety stop: camera or WiFi. Battery? Laptop closer? Then start again |

**3.7 Save the settings** (normal internet), so that nothing is lost:
```bash
git add config.json && git commit -m "Calibration measured on the car" && git push
```

## 4. Phone app on the real car
Only after `./go.sh drive` works. Start it with `./go.sh phone`; it prints a PIN.

**In WSL the phone usually cannot reach the app directly.** This way is prepared but **not tested yet**; Plan B is simpler: run `.\go phone` in native Windows.
1. In Ubuntu: `hostname -I` (first address, for example `172.18.17.44`; it changes after a restart).
2. In a Windows PowerShell **as administrator**, with that address:
   ```powershell
   netsh interface portproxy add v4tov4 listenport=8000 listenaddress=0.0.0.0 connectport=8000 connectaddress=172.18.17.44
   ```
   ```powershell
   New-NetFirewallRule -DisplayName "I2SE phone app" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow
   ```
3. Phone on the **car's WiFi**, mobile data off. Open `http://172.16.11.X:8000` = the **Windows** address beginning with 172.16.11 that `./go.sh phone` prints.
4. No page? The car's WiFi may separate devices. Then connect the phone by USB, USB tethering on, and use the laptop's address of that network.
5. Afterwards remove both: `netsh interface portproxy delete v4tov4 listenport=8000 listenaddress=0.0.0.0` and `Remove-NetFirewallRule -DisplayName "I2SE phone app"`.

| Test, in this order | Must happen |
|---|---|
| Simulator | picture moves, STOP works |
| Look only | live camera with yellow line, car stands still |
| Drive, **wheels in the air**, press STOP | wheels stop at once |
| Drive, wheels in the air, **lock the phone** | wheels stop after about 3 s |
| Drive on the track, 1 lap | press LAP at the mark, save the result |

Take a screenshot and film the phone and the car together. More: [PHONE_APP.md](../PHONE_APP.md).

## 5. Evidence checklist (we cannot come back)
Everything a run records is in `output/race_<time>/`: `original.mp4`, `overlay.mp4`, `controls.csv`, `config.json`, `result.json`.
- [x] FPV recording of the pink track, look only
- [ ] Photos of the whole track from above and of the sharpest bend
- [ ] Track: length, width, road between the edge lines, line width, dash, gap (cm)
- [ ] Car: lens height, width, wheelbase again, **with a photo of the ruler** (confirms 4 / 2.5 / 3 cm)
- [ ] Throttle (3 numbers), steering center, delay, distance in the 2 s straight drive
- [ ] Look-only lap where the line is right everywhere
- [ ] **At least one valid lap under 60 s**, filmed from outside
- [ ] At least 5 recorded runs with `result.json`, failures too
- [ ] Emergency stop and phone app on the real car, filmed
- [ ] Demo video: problem, start, one lap, stop

Before you leave, copy everything to Windows and then to our Google Drive (videos are too big for Git and are ignored by it):
```bash
tar czf ~/track-evidence.tgz output config.json && explorer.exe "$(wslpath -w ~)"
```

## 6. What we measured on 24 December
**Safety and connection** (Windows laptop, wheels in the air, 40% speed, seen by the team)
| Test | Result |
|---|---|
| Camera | 1280x720, 25.0 frames per second, longest gap 79 ms, no gap over 300 ms in 10 s |
| Steering | left, then right: correct, not inverted |
| Normal stop, frozen program, crashed program | passed |
| SPACE | passed (first tries did not count: window not clicked, laptop on another WiFi) |
| WiFi lost | wheels stopped by themselves; time not measured |

**Car size, preliminary** (measuring points and units not confirmed; marked `estimated` in `config.json`): lens 4 cm high, width 2.5 cm, wheelbase 3 cm.

**Not measured:** throttle, steering center, delay, speed, turning circle, lens angle, stopping distance.

**Look-only recording** `race_20261224_195717`: pink board, black lines, car pushed by hand, nothing sent.
- 1434 pictures, 57.3 s, 0 lost. The car really moved in the first 620; after that it stood still.
- With the old settings the program reported the line in 1333 of the 1434 pictures (93%), and in 513 of the 620 moving ones (83%).
- With the new settings: **551 of 620 moving pictures (89%)**. In most of the others hands or hair cover the line or the car is beside the road.
- "Reported" is not the same as "right". We looked at 28 of them: at least 2 followed an **edge line** (pictures 275 and 592, car beside the line). No labelled score exists for this track yet.
- After 58 s the camera stopped sending and the program made a safety stop. **We do not know why** (battery, WiFi or switched off).

**Settings changed because of this recording**
| Setting | Before | Now | Why |
|---|---|---|---|
| `controller.horizon` | 0.45 | **0.525** | read from the end of the floor in still pictures |
| `controller.dash_step` | 0.75 | **1.7** | dashes are farther apart here; best of the tried values |
| `controller.lookahead` | 0.36 | **0.27** | simulator with this geometry: 0/10 safe before, 10/10 with 0.27 |
| `car.invert_steering` | false, a guess | false, measured | steering test |

The simulator then used a guess of 20 degrees for the steering angle. With 30 degrees, as in `config.json`, 9 of 10 races are safe (one too close, with extra delay). **The simulator is no proof for the real car.**
The course-video scores in the README (97% white, 67% dark) belong to the settings **before** this change (branch `m4-web-app`).

**Original recording**
| | |
|---|---|
| Google Drive link | **PENDING - not uploaded yet**, Malak uploads it by hand and puts the link here |
| `original.mp4` | 29,493,206 bytes, MD5 `92e0669ff377489dc29bcf0e18af42b5` |

## 6b. What Doha measured on 24-25 December (her laptop, Ubuntu 24.04 / WSL, real car)
**Safety:** all 5 stop tests passed on WSL (normal stop, frozen program, crashed program, SPACE, WiFi lost). On WSL, keys are typed in the **Ubuntu window**, not in the small picture window (`hw_check.py` reads both now, Hebrew keyboard too).

| Setting | Before | Now | How |
|---|---|---|---|
| `car.steering_left` / `steering_right` | 64 / 192 | **0 / 255** | manual wheel test: the wheels keep turning all the way to 0x00 and 0xFF |
| `car.steering_center` | 128 | **110** | `straight`: 128, 126 and 122 all drifted right, 110 drove straight |
| `car.throttle_start` / `throttle_full` | 128 / 144 | **147 / 157** | `throttle`, 6 tries: moved at 144-150 (once not at all: low battery?) |
| `simulator.delay_frames` | 2 (guess) | **14** | `delay`: 521, 560, 568, 669, 850 ms, median 568 ms (includes the motor starting from standstill) |
| speed | - | about 20 cm/s at 40% | `straight`: 37, 40, 42, 40, 42 cm in 2 s |
| `controller.gain` | 1.0 | **0.4** | full range doubled the turn (1.0 zigzagged 0%-100%); 0.6 on the track; 0.4 after the delay test: simulator 12/12 safe with 10-16 frames delay, lane used 0.28 (0.6: 0.78) |
| `controller.full_lock_deg` (new) | - | **80** | gain 0.4 kept the straight smooth but reached only wheel 30% in the first bend (4 of 4 runs off there); now a target 80 degrees aside gives full lock (cube curve). Simulator with real delay: 80 safe 12/12, 70 9/12, 60 6/12 |
| `controller.expo` (new) | - | **1.5** | soft small corrections, full ones in bends: stopped the zigzag on the straight |
| `controller.smooth` | 0.2 | **0.0** | removed the delay it added |
| `controller.lookahead` | 0.27 | **0.33** | 0.36 was tried on 25 Dec: 3 of 3 runs failed already at the first bend, so back to 0.33 |
| `controller.max_angle_deg` | 55 | **55** | 45 (stronger turns) was tried with lookahead 0.36 on 25 Dec and made it worse |
| `controller.speed_max` / `speed_min` | 60 / 30 | **30 / 20** | slower in sharp bends |
| `controller.mat_min_sat` (new) | - | **60** | pink mat colour ~120, grey carpet ~24: the carpet is not mat |

**Code changes in `lane.py`** (74 automatic tests pass):
- Line lost for more than a moment -> the car stops **for good** (it once drove on after another lane's line); while lost, the wheel eases to straight.
- A target that jumps to the other side for 1-2 pictures is ignored (one wrong picture turned the car full left).
- A target at the very bottom of the picture (the car stands on an edge line) is not trusted -> stop. Once the car drove 7 s on the carpet before this.
- Motion-blurred dashes are found again (`white_line` 0.75, `min_contrast` 25): 8 of 8 problem pictures.

**Stuck stop (25 Dec):** twice the car left the mat and stood against its edge with the motor on (once for 25 s), because it still saw a line. `drive_car.py` now stops when the picture does not change for 1 s while the motor pushes (stuck car: change 0.3-1.6, real driving: 8 or more).

**Full lock (25 Dec, afternoon):** with `full_lock_deg` 80 both runs passed the first bend and the top straight (about 7 s), then failed at the second corner: the car crossed the middle line at an angle and arrived left of it, so it steered right just before the left turn. Likely cause: the 0.57 s delay. `drive_car.py` now asks FFmpeg for a low-delay stream (`LOW_DELAY=0 ./go.sh ...` switches it off); measure `./go.sh delay` again to see if it helped.

**Delay again with the low-delay stream:** 1397/-/760/759/560 ms (median 760) and 521/758/569/549/526 ms (median 549): no real change. The delay is probably mostly the motor starting from standstill and the WiFi, not the decoder.
**Slower:** `speed_max` 30 -> 20 and `speed_min` 20 -> 10 (throttle 149 / 148; 30% was 150). Less distance driven during the delay. If the car does not move or stops in bends, the stuck check stops it: go back to 30 / 20.

**Slow test result:** at 20% the car took as long to reach the first bend as at 30% (throttle 149 vs 150 is no real difference), so back to 30 / 20. 1 of 4 runs made the first bend and the top straight; at the second corner it drove off the mat and then **8 s beside the mat**, following a line it saw on the mat. New safety stop in `drive_car.py`: on a pink mat, if the floor right in front of the car is mostly not pink for 1 s, stop (on the mat 0.73-1.0 pink, beside it ~0.5). Checked on the recordings: stops 0.4 s after leaving, never in good runs or the hand lap.

**Predictive steering (25 Dec, evening)** - `predict_steer()` in `lane.py`, on when `controller.predict_frames` > 0:
1. the dashes are put on the floor in cm;
2. the commands sent in the last 14 frames (the measured 0.56 s delay) are still "in the air": a small car model (wheelbase, steering angle, speed) drives them forward to find where the car WILL be when the new command acts;
3. from there, pure pursuit to the middle-line point 12 cm away (circle through car and target).
Simulator with the real delay, 3 tracks x 4 delays: 12/12 safe, lane used 0.28 worst (old steering 11/12, 1.01). With a 40% faster car than the model: still safe on 3/3 test tracks (old: 0/3). With 30% weaker steering than the model: safe, but uses more lane (0.4-0.6). The car model numbers are estimates; the turning circle is not measured.

**Turning circle (25 Dec):** full left at 30%: 40 cm across (radius 20 cm); full right: 24 cm (radius 12 cm). The prediction had assumed about 5 cm (30 degrees, 3 cm wheelbase), so it thought the car was turning much harder than it does: the first predictive run turned only to 23-30% in the first bend and left the mat. Now `predict_steer` uses the measured radii (`turn_r_left_cm`, `turn_r_right_cm`). Simulator with that weak steering: old steering 3/6 safe (off on all R20 runs), predictive 6/6, lane used 0.14 worst.
Note: **left is the weak side** and both sharp corners are left turns. If the second corner is tighter than 20 cm at the middle line, the car cannot follow the line exactly there; it must use the outer half of the lane.

**Ruler photo (25 Dec):** camera lens 3 cm above the mat; dash + gap = 5.8 cm (dash ~3.4, gap ~2.4); middle line to edge line ~5.9 cm; car ~7.5 x 3.2 cm. Put into `config.json` (simulator sizes, `controller.step_cm`). Simulator car speed set to the measured 50 cm/s at 100%.
**Turning problem:** in the same photo the inner edge line of our lane turns with a radius of only ~6 cm, so the middle line ~12 cm and the outer edge ~18 cm. The car's tightest **left** circle is 20 cm radius. If the sharp left corners are like this, the car cannot stay in the lane there at any speed (the lecturer: "if the track is not possible, ask for a change, do not change the hardware"). Check: put the car at the corner entry and drive it at full left by hand (`./go.sh pulse --wheel 0 --speed 30 --seconds 3`).
Predictive steering on the car (4 runs): swung 0%-100% even on the straight; one run made the first bend. Not good yet.

**Full-left test at the second corner (25 Dec, side video):** the car started on the middle line of the top straight and drove 3 s at full left (`pulse --wheel 0`). It ran onto the **outer edge line** of the hairpin and left the lane before finishing the turn. So this corner is **not possible for our car** inside the lane, with any software: tightest left circle 40 cm across, the hairpin's outer edge only about 36 cm. Lecturer's advice for this case: ask for another track, do not change the car. Next: the practice tracks on Sunday 27 Dec.
Predictive steering is switched off again (`predict_frames` 0) until it is tuned; it swung 0%-100% on the car. The steering that worked best on the straight and the first bend is back.

**Reverse direction (25 Dec):** the first bend (now right) worked; the next left bend (lower S) failed with the wheel only at 20-30%. No trim knob on the car. Now left steering is multiplied by turn_r_left / turn_r_right (1.67), so a left bend gets the same real turn as a right one; on the hand lap the left bends now reach full left (0-11%), right bends 82-89%.

**Drives (30%):** the right straight is smooth, the first left bend and the top straight work. **Every run so far failed at a sharp left bend near the mat edge** (the second corner, and the left bend of the S): the car reaches it on the outside and turns too late. The last 4 settings above were made for this and are **not tried on the car yet**. A hand-pushed lap (`race_20261224_235936`) found the line in 98% of pictures, right in every bend.

**Next:** `./go.sh drive 40 30` from the start of the right straight, 2-3 times; then a full lap, faster, 5 recorded races, phone app.

## 6c. What went wrong so far, and what was changed (25 Dec, evening)

| Problem seen on the car | Real cause | What was done |
|---|---|---|
| Weaving on the straight | 0.55 s delay (WiFi + motor + camera), measured with `go.sh delay` | soft small corrections (`expo` 1.5), lost-line and jump guards |
| Too little steering in bends, mostly left | the car turns left much less than right (circles 40 cm vs 24 cm across) | left steering x 20/12 in the controller |
| Second corner (top-left hairpin) never passed | **physically too tight**: at full left the car drives over the outer edge line (side video 25 Dec) | not a software problem; use a track with wider bends |
| Settings that were good in the simulator were bad on the car | **the simulator car turned 4 times tighter than the real one** (wheelbase 3 cm / 30 deg = radius 5 cm) | simulator now uses the measured circles (`simulator.turn_r_left_cm` 20, `turn_r_right_cm` 12); test `CarModelTest` |
| Predictive steering swung 0-100% | depends on numbers we can only estimate | switched off (`predict_frames` 0) |

With the realistic simulator, the steering was searched again on the planned tape oval (straights 60 cm, middle-line bend radius 35 cm, lane 12 cm; `docs/tape_track_plan.svg`, track `tape_oval`). **gain 0.8, expo 1.5, lookahead 0.36** was safe in 8 of 8 cases (both directions, +3 frames delay, 15% weaker steering, 30% faster car, slow motor and a 2 cm bad start, the big oval, test_loop); the neighbours gain 0.7-0.9 and lookahead 0.36-0.39 are safe too. About 25 s per lap in the simulator. Not yet tried on the car.

**Bend exit (25 Dec, 22:00 runs):** with gain 0.8 / lookahead 0.36 both directions passed the first bend, then over-turned after it: the full-lock commands still in the air (0.55 s) kept turning the car, it faced across the track and swung 0-100%. The simulator showed the same only once its speed was made like the real car (no slow-down in bends: 20% and 30% give the same real speed, so `speed_min` is now 30). Fix: **turn-ahead** (`yaw_frames` 14, `yaw_gain` 0.5): the controller adds up how far the commands in the air will still turn the car (measured circles) and aims as if that turn already happened, so the wheel straightens before the overshoot. Realistic simulator at real speed: 6 of 6 safe (was 2 of 6); yaw_gain 0.5-0.7 all safe. Test `TurnAheadTest`. Not yet tried on the car.

**Speed for bends (25 Dec, night):** the controller now looks at how much the dashed line turns ahead (`line_bend`) and slows to `speed_min` 15 before a bend it sees (`bend_slow_deg` 35), at once; after the bend, and at the start, it speeds up only `accel_pct_s` 20 % per second up to `speed_max` 50. Realistic simulator at real speed: 6 of 6 safe, worst use of the lane 0.32 (was 0.71), about 31 s per lap of the tape oval. If the car stops in a bend (too little power at 15 %), set `speed_min` 20. Test `BendSpeedTest`. Not yet tried on the car.

**Reverse runs 26 Dec 02:17 (side video 02.19.42):** the car turned right too long at the first bend, crossed to the edge between two folds of the snake and then steered left back to its own dashes (looked like "turning left at the wrong time"). Predictive steering (`predict_frames` 14, pure pursuit from where the car WILL be after the 0.55 s delay, measured circles, measured floor scale) is back on: in the realistic simulator it was the best of all versions (worst lane use 0.19 vs 0.32) and stayed best with a 60% faster or 30% slower car, 25% stronger/weaker steering and ±4 frames delay. Its earlier swinging on the car was before the floor scale (camera 3 cm, dash step 5.8 cm) and the speed planning existed. `yaw_frames` 0 (prediction covers it).

**26 Dec 03:50 runs:** predictive steering swung 0-100% on the car again (two runs) -> off again (`predict_frames` 0, `yaw_frames` 14 back). The bends felt fast: the motor has almost no slow speed (15% = byte 148, 30% = byte 150, nearly the same). Now `crawl_duty` 0.5: in a sharp bend the car drives only every second frame and coasts in between (in a gentle bend more, on a straight always). `stuck()` and `off_mat()` keep working through the short coasting gaps.

**26 Dec (Doha: "better"):** two more changes. (1) In bends the car ran between the dashes and an edge line: `center_gain` 0.3 also steers toward the nearest dash beside the car (cross-track term); simulator average distance from the line smaller in 5 of 6 cases. (2) Slowing for a bend is now gradual (`decel_pct_s` 40) and a bit less (`crawl_duty` 0.6). Simulator now also reports `mean_off_center_cm`. Test `StayOnLineTest`.

**26 Dec 04:28 (side video 04.28.52): best run so far.** Reverse direction: right straight, bottom-right corner, bottom straight and the bottom-left U-turn (right, full lock for 4 s) passed; lost after 13.6 s when heading into the inner part. On the right straight the car ran a little left of the dashes (wheel steady ~62%) and entered the first corner wide. Changes: `center_gain` 0.45 (pull onto the dashes harder), `crawl_duty` 0.7 (a bit faster in bends, as Doha asked). lookahead 0.38 was checked and was worse.

**26 Dec 04:38-04:41 (side video 04.41.46):** best run `race_20261226_043832` drove about 80% of the lap in reverse (right straight, both bottom corners, the bottom U-turn, up through the inner snake) and stopped at the top-left U-turn (a right turn in reverse) with the wheel at only 65-85%. The next two runs stopped at the bottom U-turn the same way (wheel 85-94). Two causes, two changes: (1) inside a long bend the turn-ahead took off the whole coming turn -> `exit_only_yaw` true (only at bend exits); (2) on every straight the wheel stood at ~62% and the car still ran left of the dashes (the car pulls) -> `trim_rate` 0.08 learns that pull on straight road. Simulator got a `steer_bias` option for a pulling car.

**26 Dec 05:00 runs:** still stopping at the bottom U-turn. As Doha asked: right turns get less wheel (`right_scale` 0.85) and left bends are a bit faster (`crawl_duty_left` 0.85). Simulator: all still on the road, a little more lane used.

**26 Dec 05:10 runs (assignment re-read: 1 full lap < 60 s in the lane):** every early stop was in a U-turn with the wheel at 70-87%, never full. Added `bend_ff`: in sharp bends (dashed line bending > 50 deg ahead) the steering grows with the bend, up to full lock. Replay of the failed runs: wheel 97-100% through the U-turns. `right_scale` now only softens gentle right turns, not U-turns. Simulator: all tracks still safe.

**26 Dec 05:40 (Doha: first bend goes too far right):** on the right straight the wheel stood at ~61% and the car drifted right of the dashes before the first (right) bend - the low camera sees the corner far ahead and the car cut toward it. `center_gain` 0.45 -> 0.65 (stronger pull onto the nearest dash) and `right_scale` 0.85 -> 0.75 (gentle right turns). Replay: wheel on the straight ~61% -> ~54%. Simulator: all tracks that were safe stay safe.

**26 Dec 06:10 (Doha: first bend now on the line; after it the car does not go straight; keep the second bend as it was):** run 061046 entered the first bend at speed 36% and after it slammed full left for 1 s (the car had turned too far right during the 0.57 s delay, then over-corrected). `yaw_gain` 0.5 -> 0.8 (straighten the wheel earlier at bend exits; inside U-turns it stays off, `exit_only_yaw`) and `speed_max` 50 -> 35 (no fast arrival at bends). Simulator: all 6 scenarios safe for the first time (the hard test_loop too). The second bend (bottom U) logic is unchanged.

**26 Dec (Doha):** with yaw_gain 0.8 / speed_max 35 the first bend got worse -> back to yaw_gain 0.5, speed_max 50 (the settings with which the first bend stayed on the line).

## 7. Project status
| Milestone | Branch | Status |
|---|---|---|
| Teammate's first version | `main` | unchanged |
| M1 safety: watchdog, recording | in M3a | done |
| M2 line detection, both track styles | in M3a | done |
| M3a hardware tools, benchmark, training | `m3a-hardware-prep` | done, used on the real car |
| M4 phone app, simulation review, testing strategy, SRS | `m4-web-app` | done, pretend car only |
| M3b track tests | `race-pink-track` | **driving by itself: half a lap so far** |

| Assignment requirement | Status |
|---|---|
| Problem and scope, SRS, simulation review, testing strategy | written; update with the real results |
| Simulator and control loop in it | done, car numbers mostly guesses |
| Middle line, wheel and speed on a real FPV video | done on course videos and on our own car's video |
| Training and benchmark | done in the simulator; repeat with measured numbers |
| Phone app | done with a pretend car; **real phone and real car pending** |
| One autonomous lap under 60 s in the lane | **pending** |
| Recorded races: original, overlay, CSV | recorder works on the real car; **races pending** |
| Recorded demo, conclusion | **pending** |

**Known limits**
- Drives by itself, but has not yet passed the sharp left bends near the mat edge (see 6b).
- When the car stands beside the road, an edge line can be taken for the middle line.
- The dark mat is not reliable (8 of 12 test frames).
- The M3a version sometimes ends with an abort message on Linux after its work is done; fixed since M4.
- The `pulse` test does not notice lost WiFi. `drive` stops when the camera picture stops (tested with a pretend car).

**Tested for this branch:** 71 automatic tests on Ubuntu 24.04 (WSL) with a fresh install; the commands without a car. **Not tested:** WSL with the real car, SPACE pressed by hand in a WSL window, the WSL phone route.

## WiFi lost on Windows
Wheels in the air; starts without a question:
```powershell
$j = Start-Job { Start-Sleep 6; netsh wlan disconnect }; '' | .\go pulse --speed 40 --seconds 10
```

## 8. Send back to Malak
1. The pushed `config.json` (3.7) and its commit code.
2. The Google Drive link of `track-evidence.tgz`.
3. Photos, side videos, lap times, and what went wrong.
