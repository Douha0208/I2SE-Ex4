# Hardware checklist (Windows, no track needed)

Do the steps in order. Copy each command into **PowerShell**, one at a time. Write results in the [table](#results).

> **Safety.** One person at the laptop, one next to the car. **To stop:** click the small window and press **SPACE**,
> or press **Ctrl+C** in PowerShell, or pick the car up. **If a step fails, stop there and send us the text or a photo.**

## A. Install - on both computers, with normal internet

1. [ ] Install **Python 3.12 (64-bit)** from https://www.python.org/downloads/windows/ and tick **Add python.exe to PATH**.
2. [ ] Install **Git** from https://git-scm.com/download/win (keep clicking Next) and **VLC** from https://www.videolan.org .
3. [ ] If `C:\I2SE-Ex4` already exists (from the ZIP), rename it first. Open a **new** PowerShell (Start -> type `powershell`). Download our test version. A browser window asks you to log in to GitHub.
   ```powershell
   git clone -b m3a-hardware-prep https://github.com/Douha0208/I2SE-Ex4.git C:\I2SE-Ex4
   ```
4. [ ] Go into the folder. **Do this again in every new PowerShell.**
   ```powershell
   cd C:\I2SE-Ex4
   ```
5. [ ] Check the version. Both computers must show the **same code** as in our message:
   ```powershell
   git rev-parse --short=7 HEAD
   ```
6. [ ] Install the packages (two commands):
   ```powershell
   py -3.12 -m venv .venv
   ```
   ```powershell
   .venv\Scripts\python -m pip install -r requirements.txt
   ```
7. [ ] Run the tests (about 3 minutes). The end must say **`OK (skipped=1)`**.
   ```powershell
   .venv\Scripts\python -m unittest discover -s tests
   ```

## B. Connect - from here on only ONE computer uses the car

8. [ ] Charge the car fully. Switch it on. Connect Windows to its WiFi (`FPV-...`). "No internet" is normal.
9. [ ] VLC -> Media -> Open Network Stream -> `rtsp://172.16.11.1/live/ch00_1`. You see the picture? **Close VLC.**

## C. Camera - nothing moves

10. [ ] Car on the floor. Measure the height of the **middle of the lens** above the floor.
11. [ ] Put a box about 1 m in front, with a small mark on it at **exactly that height**.
12. [ ] Stand an A4 sheet upright, wide side down, straight in front, **50 cm** from the lens. The mark must stay visible.
13. [ ] Run this and click what the picture asks for: the mark, the left edge, the right edge of the paper.
    If Windows asks about the firewall, click **Allow**.
    ```powershell
    .venv\Scripts\python src\hw_check.py camera
    ```
    Good: 20-30 frames per second, **0 gaps over 300 ms**, horizon 0.40-0.50, focal 0.35-0.70.
14. [ ] The program prints two lines with `config.py set`. **Copy and run both.** They save the result.

## D. Wheels in the AIR - car on a box, wheels touch nothing

15. [ ] Steering: first left, then right? Run the printed line.
    ```powershell
    .venv\Scripts\python src\hw_check.py steering
    ```
16. [ ] **The five stops.** Answer what you really see.
    ```powershell
    .venv\Scripts\python src\hw_check.py stops
    ```
    - One of the first four fails: **do not put the car on the floor.** Stop here and tell us.
    - "WiFi lost" fails: a program cannot stop the car then. Always keep a hand next to it.
    - The wheels never turn: run it again with ` --speed 60` at the end.
17. [ ] Connect to the car's WiFi again.

## E. On the FLOOR - flat, 3 m free, full battery

18. [ ] When does it start to move? Press **M** when it moves. Do it **3 times**, run the printed lines of the **largest** result.
    ```powershell
    .venv\Scripts\python src\hw_check.py throttle
    ```
19. [ ] Does it drive straight?
    ```powershell
    .venv\Scripts\python src\hw_check.py pulse --speed 40 --seconds 2
    ```
    It goes left: use a number 2 higher. It goes right: 2 lower. Repeat until it is straight. **Save the number, also if it stays 128:**
    ```powershell
    .venv\Scripts\python src\config.py set car.steering_center 128
    ```
20. [ ] Speed: measure how far it drives in **1 s** and in **3 s** (cm, from start to end).
    ```powershell
    .venv\Scripts\python src\hw_check.py pulse --speed 40 --seconds 1
    ```
    ```powershell
    .venv\Scripts\python src\hw_check.py pulse --speed 40 --seconds 3
    ```
21. [ ] Turning circle, left and right: measure the diameter (cm, middle of the car to middle of the car).
    ```powershell
    .venv\Scripts\python src\hw_check.py pulse --speed 40 --seconds 4 --wheel 0
    ```
    ```powershell
    .venv\Scripts\python src\hw_check.py pulse --speed 40 --seconds 4 --wheel 100
    ```
22. [ ] **Delay - the most important number.** The camera looks at boxes or books; nobody moves. Run the printed line.
    ```powershell
    .venv\Scripts\python src\hw_check.py delay
    ```
23. [ ] With a ruler: front axle to rear axle, and the width of the car (outside of the wheels).

## F. Save and send

24. [ ] Type in what you measured. Not measured, and all TRACK questions: just Enter. At the end answer `y`.
    ```powershell
    .venv\Scripts\python src\calibrate.py
    ```
25. [ ] Must say **READY**:
    ```powershell
    .venv\Scripts\python src\config.py ready
    ```
26. [ ] Send us these three things: `C:\I2SE-Ex4\config.json`, `C:\I2SE-Ex4\output\hw_camera.png`, and the table below.
27. [ ] **Wait for our answer.** We train the controller with your numbers and tell you the first safe speed.
    After that: [TRACK_DAY.md](TRACK_DAY.md).

## Results
| Step | Measurement | Result |
|---|---|---|
| 5 | Version code (both computers) | |
| 7 | Tests end with OK? (both computers) | |
| 10 | Camera height (cm) | |
| 13 | Picture size, frames per second, longest gap | |
| 13 | Horizon, focal | |
| 15 | Left first, then right? | |
| 16 | Normal stop / frozen / crashed / SPACE: OK? | |
| 16 | Stops by itself when the WiFi is lost? | |
| 18 | Throttle start, 3 tries | |
| 19 | Steering center | |
| 20 | Distance in 1 s / in 3 s at 40% (cm) | |
| 21 | Circle left / right (cm) | |
| 22 | Delay: median, smallest, largest (ms) | |
| 23 | Axle to axle / car width (cm) | |
