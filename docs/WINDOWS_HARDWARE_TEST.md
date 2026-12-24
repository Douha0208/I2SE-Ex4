# Testing the car on Windows, step by step

For beginners. No track is needed for parts 1-4. **Keep the wheels off the ground until part 4.**
Write every result in the table at the end.

## 1. Install (while you still have internet)
1. Install Python 3.10 or newer from python.org and tick **Add python.exe to PATH**. Install VLC.
2. Open PowerShell in the project folder and run:
```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m unittest discover -s tests
```
The last line must end with `OK` (it takes about a minute; one test is skipped on Windows).

## 2. Camera only (nothing is sent to the car)
1. Charge the car, switch it on, connect Windows to its WiFi.
2. VLC -> Media -> Open Network Stream -> `rtsp://172.16.11.1/live/ch00_1`. Then close VLC.
3. Run (allow Python if the Windows firewall asks):
```powershell
.venv\Scripts\python src\drive_car.py --dry-run --show --seconds 20
```
Write down the line `Camera: ... measured ... fps`.

## 3. Wheels in the air
Use `beginner_car_control.py` from the course starter code (click its window first).

| Test | Do this | Good result |
|---|---|---|
| Steering | `A`, `D`, `C` | left, right, straight; both sides turn the same amount |
| Throttle | `W`, then `SPACE` | wheels turn forward, then stop |
| Car's own stop | `W`, then switch off the laptop's WiFi | wheels stop by themselves; write down after how long |

**If the wheels do not stop when the WiFi is off: no software can stop the car in that case.
Always keep a hand next to the car.**

Then our program. Hold the car so that the camera sees a dashed black line on white paper:
```powershell
.venv\Scripts\python src\drive_car.py --show --seconds 30
```
| Test | Do this | Good result |
|---|---|---|
| Emergency stop | click the window, press `SPACE` | wheels stop at once |
| Ctrl+C | press it in PowerShell | wheels stop at once |
| Crash | Task Manager -> Details -> end the python.exe that uses the most CPU | wheels stop within half a second |
| Lost line | turn the camera to an empty white wall or paper | wheels slow down and stop (about 0.4 s) |

If the wheels do not turn at all, the speed cap may be too low for the motor: add `--max-speed 60`.
Known weakness: the program can see a "line" in shoes, hands or furniture, and then the wheels keep turning.

## 4. Measure on the floor
| What | How | Where in `config.json` |
|---|---|---|
| Camera delay | film a running phone stopwatch with the car, photograph stopwatch + laptop screen together, 5 times | part of `delay_frames` (40 ms = 1) |
| Command delay | slow-motion film of the key press and the wheels | part of `delay_frames` |
| Speed | seconds for 1 metre | `max_speed_cms` (at speed 100%) |
| Straight | does it drive straight at wheel 50%? | `steering_center` |
| Smallest throttle that moves the car | raise slowly | `throttle_start` |
| Camera height, wheelbase | ruler | `cam_height_cm`, `wheelbase_cm` |
| Turning circle, left and right | full steering, measure the diameter | needed for the track; tell the team |

After measuring, change `value` **and** set `"source": "measured"`.
`python src/config.py` lists what is still a guess.

## Results
| Test | Result | Date / who |
|---|---|---|
| Camera size and fps | | |
| Steering direction, left = right? | | |
| Car stops by itself without WiFi? After how long? | | |
| SPACE / Ctrl+C / crash / lost line | | |
| Camera delay, command delay | | |
| Smallest throttle, speed | | |
| Camera height, wheelbase, turning circles | | |
