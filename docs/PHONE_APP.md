# The phone app

Start, watch and **STOP** the car from any phone browser. Nothing to install on the phone.
The computer does all the driving; the phone only presses the buttons.

## Try it now (no car needed)
1. Phone and computer on the same WiFi. On the computer:
```powershell
.venv\Scripts\python src\web_app.py
```
2. Windows asks about the firewall: tick **private and public networks**, then **Allow**.
3. Type the printed address into the phone's browser, for example `http://192.168.1.20:8000`.
4. Type the **PIN** from the computer, choose **Simulator**, press **Start**.

## With the car
Only after the [hardware checklist](WINDOWS_HARDWARE_TEST.md): all stops must work first.
1. Connect the computer **and the phone** to the car's WiFi (`FPV-...`). "No internet" is normal; stay connected. Switch
   **mobile data off** on the phone, otherwise it may look for the address on the internet.
2. Start the app as above and use the printed address that begins with `172.16.11.`
3. First **Look only**: the car does not move. Is the yellow line right?
4. Then **DRIVE**. Press **LAP finished** at every lap. At the end type in the laps and how often a wheel left the lane.

**The phone cannot open the page?** Some car WiFis do not let two devices talk to each other. We have not tested ours yet. Then
connect the phone to the computer with a USB cable, switch on *USB tethering* on the phone, start the app again and use the other
address it prints. Without the phone, `drive_car.py --show` works as before.

## What stops the car
| | |
|---|---|
| **STOP** button | always on the screen, needs no PIN, anybody can press it |
| Phone locked, page closed or WiFi lost | the car stops after 3 seconds, because nobody could press STOP |
| Camera or program problem | the watchdog, as always |
| **Ctrl+C** on the computer | stops the car and ends the app |

Keep the phone's screen on during a run. **A person still stands next to the car:** when the WiFi is gone, no button works.
The page is not encrypted: use it only on your own or the car's WiFi.
