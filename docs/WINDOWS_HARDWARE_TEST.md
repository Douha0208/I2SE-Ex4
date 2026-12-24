# Part A: prepare the car on Windows (no track needed)

For beginners. Do the parts in order and write every result in the table at the end.
All commands go into **PowerShell**. You can copy them one by one.

**Safety:** wheels in the air for part 4. A person stands next to the car in every test.
To stop: click the small window and press **SPACE**, or press **Ctrl+C** in PowerShell, or pick the car up.

## 1. Install (needs internet, once)
1. Install **Python 3.12 (64-bit)** from https://www.python.org/downloads/windows/ . In the first window tick
   **Add python.exe to PATH**. (If typing `python` opens the Microsoft Store, Python is not installed yet.)
2. Install VLC from https://www.videolan.org .
3. Unzip the project to `C:\I2SE-Ex4`, so that `C:\I2SE-Ex4\config.json` exists. Do not use OneDrive or a network folder.
4. Open PowerShell (Start menu -> type `powershell`) and run:
```powershell
cd C:\I2SE-Ex4
```
```powershell
py -3.12 -m venv .venv
```
```powershell
.venv\Scripts\python -m pip install -r requirements.txt
```
```powershell
.venv\Scripts\python -m unittest discover -s tests
```
The last command takes about 3 minutes. It must end with `OK (skipped=1)`. If not, send us the text and stop here.

**Every time you open a new PowerShell, first run `cd C:\I2SE-Ex4`.**

Optional: see it work without the car (needs a course video, for example `7.mp4`, in `C:\I2SE-Ex4\videos`):
```powershell
.venv\Scripts\python src\process_video.py videos\7.mp4 --show
```

## 2. Connect
1. Charge the car and the laptop. Switch the car on. Connect Windows to its WiFi (`FPV-...`). "No internet" is normal; stay connected.
2. VLC -> Media -> Open Network Stream -> `rtsp://172.16.11.1/live/ch00_1`. You must see the picture. **Then close VLC.**
3. If Windows asks about the firewall for Python: click **Allow**.

## 3. Camera (nothing moves)
1. Put the car on the floor. Measure the height of the **middle of the lens** above the floor.
2. Put a box about 1 m in front and stick a small mark on it at **exactly that height**. (Its row in the picture is the horizon.)
3. Put an A4 sheet standing upright, wide side down (29.7 cm), straight in front, **50 cm** from the lens.
   The mark must stay visible above or beside it.
4. Run it and click where the picture tells you: the mark, then the left and the right edge of the paper.
```powershell
.venv\Scripts\python src\hw_check.py camera
```
Good: about 20-30 frames per second and **0 gaps over 300 ms**. Copy the two `config.py set ...` lines it
prints and run them, with `.venv\Scripts\python` in front, like this (use YOUR numbers):
```powershell
.venv\Scripts\python src\config.py set controller.horizon 0.45
```
We expect a horizon between 0.40 and 0.50 and a focal between 0.35 and 0.70. Something else: measure again.

## 4. Wheels in the air
Put the car on a small box so that no wheel touches anything.
```powershell
.venv\Scripts\python src\hw_check.py steering
```
```powershell
.venv\Scripts\python src\hw_check.py stops
```
`stops` tests five things: normal stop, frozen program, crashed program, SPACE, and WiFi lost. Answer what you **see**.
- One of the first four fails -> **do not drive on the floor.** Tell us.
- "WiFi lost" fails -> no program can stop the car then. Always keep a hand next to it, and keep the laptop near.
- The wheels never turn -> add `--speed 60`.

After the WiFi test, connect to the car's WiFi again.

## 5. On the floor (1-3 m free, flat, full battery)
**a) When does it start to move?** Do it 3 times and save the largest number (run the printed lines).
```powershell
.venv\Scripts\python src\hw_check.py throttle
```
**b) Straight?** If it drives to the left, raise `car.steering_center` by 2 and try again; to the right: lower it.
```powershell
.venv\Scripts\python src\hw_check.py pulse --speed 40 --seconds 2
```
```powershell
.venv\Scripts\python src\config.py set car.steering_center 128
```
Run the second line also when 128 was right: it marks the value as measured.

**c) Speed.** Drive two pulses and measure both distances from start to end, in cm:
```powershell
.venv\Scripts\python src\hw_check.py pulse --speed 40 --seconds 1
```
```powershell
.venv\Scripts\python src\hw_check.py pulse --speed 40 --seconds 3
```
**d) Turning circle**, full left and full right. Measure the diameter (middle of the car to middle of the car):
```powershell
.venv\Scripts\python src\hw_check.py pulse --speed 40 --seconds 4 --wheel 0
```
```powershell
.venv\Scripts\python src\hw_check.py pulse --speed 40 --seconds 4 --wheel 100
```
**e) Delay.** The camera must see many details (books, boxes) and nobody may move:
```powershell
.venv\Scripts\python src\hw_check.py delay
```
Run the line it prints. **This is the most important number:** up to about 160 ms is fine. From 200 ms on,
do not drive on the track before we have looked at it together.

**f) With a ruler:** camera height, front axle to rear axle, car width.

Now type everything in. Enter = not measured (leave the TRACK questions empty):
```powershell
.venv\Scripts\python src\calibrate.py
```

## 6. First self-driving test on paper (recommended)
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

## 7. Ready?
```powershell
.venv\Scripts\python src\config.py ready
```
`READY` and all four program stops OK -> go on with [TRACK_DAY.md](TRACK_DAY.md).
**Send us `config.json`, `output\hw_camera.png` and this table.** We then train the controller again with your numbers.

## Results
| Test | Result | Date / who |
|---|---|---|
| Unit tests on Windows: OK? | | |
| Picture size, frames per second, longest gap | | |
| Horizon, focal | | |
| Steering: left first, then right? | | |
| Stops: normal / frozen / crashed / SPACE | | |
| Stops by itself when the WiFi is lost? | | |
| Throttle start (3 tries) | | |
| Steering center | | |
| Speed: distance after 1 s and after 3 s at 40% | | |
| Turning circle left / right | | |
| Delay: median, smallest, largest | | |
| Camera height, axle to axle, car width | | |
| Paper strip: yellow line right? Stopped at the end? | | |
