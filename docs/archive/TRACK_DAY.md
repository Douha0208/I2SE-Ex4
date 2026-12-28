> **Historical note, not current documentation.** Written during the project and kept as a record. For the submitted system read the [README](../../README.md).

# Part B: at the track

Only after [part A](../WINDOWS_HARDWARE_TEST.md). One person at the laptop (window clicked, finger on **SPACE**),
one person next to the car. **Nobody else touches the car or the laptop during a run.**
Bring: chargers, tape measure, A4 paper, tape, this page printed, a USB stick.

## 0. At home: first self-driving on paper (recommended)
Tape white paper to a strip of about 40 x 150 cm and draw or tape a dashed black middle line.
`h` = your camera height. Example for h = 5 cm:

| | rule | h = 5 cm |
|---|---|---|
| dash length | 0.3 x h | 1.5 cm |
| gap between dashes | 0.45 x h | 2.3 cm |
| dash width | 0.1 x h | 0.5 cm |
| solid edge lines, left and right of the middle | 1.4 x h | 7 cm |

Look first (nothing is sent). The **yellow line** must lie on the dashes:
```powershell
.venv\Scripts\python src\drive_car.py --dry-run --show --seconds 20
```
Then let it drive for 3 seconds. At the end of the paper it must stop by itself:
```powershell
.venv\Scripts\python src\drive_car.py --show --seconds 3
```

## At the track
Start every PowerShell with `cd C:\I2SE-Ex4`. **Every run is recorded by itself** in `output\race_<time>`
(original.mp4, overlay.mp4, controls.csv). After **every** run write down what you saw:
```powershell
.venv\Scripts\python src\review_run.py --laps 0 --off 0 --note "what happened"
```
With the [phone app](../PHONE_APP.md) you type the same numbers on the phone instead.
`--laps` = full laps, `--off` = how often a wheel left the lane. It must say `recording  valid`.

## 1. Set up (10 minutes)
1. Measure the track (road between the edge lines, line width, dash, gap), type it in; Enter for all other questions:
```powershell
.venv\Scripts\python src\calibrate.py
```
2. Everything measured?
```powershell
.venv\Scripts\python src\config.py ready
```
3. On the dark mat (**not reliable yet: 8 of 12 test frames right**) add `--style dark` to every `drive_car.py` command.

## 2. Look, do not drive
Push the car **slowly by hand** once around the whole track:
```powershell
.venv\Scripts\python src\drive_car.py --dry-run --show --seconds 90
```
**Go on only if** the yellow line lies on the dashed line everywhere, also in the sharpest bend, and
`review_run.py` shows `line_seen_percent` of 95 or more. If not, go to the table below.

## 3. First runs: slow and short
**Delay measured above 200 ms? Add `--max-speed 30`, and stop if it leaves the line in a bend.**
Put the car on the middle line, pointing along it. Go to the next line only when the one before went well **twice**.
```powershell
.venv\Scripts\python src\drive_car.py --show --seconds 3
```
```powershell
.venv\Scripts\python src\drive_car.py --show --seconds 10
```
```powershell
.venv\Scripts\python src\drive_car.py --show --seconds 25
```

## 4. A full lap
```powershell
.venv\Scripts\python src\drive_car.py --show --seconds 60
```
This is the goal: **1 lap in less than 60 s, no wheel outside the lane, nobody touching.**
Do it 5 times. Copy the `output` folder to the USB stick **before** changing anything else.

## 5. Faster (only after 3 good laps in a row)
```powershell
.venv\Scripts\python src\drive_car.py --show --seconds 60 --max-speed 50
```
Then 60. Went off? Go back to the last good speed. Save the best one:
```powershell
.venv\Scripts\python src\config.py set car.speed_cap 50 chosen
```

## When it goes wrong
Look at that moment in `overlay.mp4` first. **Change one thing, then test again.** Write old and new value in the note.

| What you see | Try |
|---|---|
| Yellow line is **not** on the dashes | horizon wrong (measure again), wrong `--style`, strong shadow or lamp on the track |
| No yellow line, the car stops | `controller.dash_step`: is it (dash + gap) / camera height? Can the camera see 3 dashes? |
| Cuts the bends on the inside | `controller.lookahead` lower by 0.03 |
| Goes wide in bends | `controller.gain` higher by 0.2; or drive slower: `--max-speed 35` |
| Zigzag on the straight | `controller.gain` lower by 0.2, or `controller.lookahead` higher by 0.03 |
| Always a bit to one side on the straight | `car.steering_center` by 2 |
| Does not start or stops in bends | battery; `controller.speed_min` higher by 5; `car.throttle_start` higher by 1 |
| `TRIPPED: camera frames too old` | WiFi: laptop closer, other phones off that WiFi, close VLC |
| Turns away from the line | `car.invert_steering` |

Example of a change:
```powershell
.venv\Scripts\python src\config.py set controller.lookahead 0.30 chosen
```
Back to the start: copy `config.json` from the folder of a good run (every run keeps its own copy).

## 6. Before you leave
List of all runs:
```powershell
.venv\Scripts\python src\review_run.py --list
```
Copy `output` and `config.json` to the USB stick. New videos from this track are also
needed to check the detection on frames it has never seen.
