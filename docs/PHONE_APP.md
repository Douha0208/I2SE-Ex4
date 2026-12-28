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

## With the car: phone on the USB cable
**The car's WiFi accepts only one device, and that is the laptop.** So the phone is connected to the laptop with a USB cable.
Tested on 27 December 2026 with a Samsung phone, Windows 11 and the program in WSL: live camera and simulator work.

**Only once, for WSL** (native Windows does not need this). In Ubuntu run `hostname -I` and put the first address into the first command.
Run both in **PowerShell as administrator**:
```powershell
netsh interface portproxy add v4tov4 listenport=8000 listenaddress=0.0.0.0 connectport=8000 connectaddress=172.18.17.44
```
```powershell
New-NetFirewallRule -DisplayName "I2SE phone app" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow
```
The Ubuntu address can change after a restart. Then remove the old rule (last section) and add the new address.
In the first command, `172.18.17.44` is the address of **our** computer: replace it with yours.

**Every time:**
1. Phone: WiFi off, USB cable in, then *Settings > Connections > Mobile Hotspot and Tethering > USB tethering* on.
2. Laptop: connect to the car's WiFi (`WL_FPV_CAR_...`). "No internet" is normal.
3. Laptop: start the app. It prints a **PIN**.
```bash
FAST_VIDEO=1 ./go.sh phone
```
   Native Windows: `$env:FAST_VIDEO="1"; .\go phone`
4. Find the USB address: `ipconfig` on Windows, or `/mnt/c/Windows/System32/ipconfig.exe | grep -a IPv4` in Ubuntu. It is the address that is
   **not** `172.16.11.x` (car), `172.18.x.x` (WSL) or `192.168.56.1` (VirtualBox). It can change every time.
5. Phone browser: `http://THAT-ADDRESS:8000`
6. First **Look only**: is the yellow line right? Then **DRIVE**: time **60 s**, highest speed **50** (the page starts at 40).
   **Read the number again before Start: it must say 50 %.** At 25% our car did not finish a lap in 60 s.
7. Press **LAP finished** only when the car is back at the **start position**, not after a bend. At the end type in the laps and how often a wheel left the lane, and save. The Start form comes back only after saving.

**No new address after switching tethering on?** Switch tethering off, pull the cable out, wait 10 seconds, use the same USB port, switch it on again.
The first time, Windows installs the driver and may need this. Bluetooth tethering is the second choice; we did not test it.
Without the phone, `./go.sh race` works as before.

**After Save, a phone run can be listed with "different lengths ... 56" (one picture less) although it is complete.** The fast live-video option stays on in the
app and the check then misses one picture. Check again on the laptop; this also corrects `result.json`:
```bash
./go.sh review --laps 1 --off 0 --note "what you saw"
```

## What stops the car
| | |
|---|---|
| **STOP** button (real car: works, 27 December, wheels in the air) | always on the screen, needs no PIN, anybody can press it |
| Phone locked, page closed or cable pulled out (cable tested on the real car, 27 December, wheels in the air) | the car stops, set to 3 seconds (not timed on the real car), because nobody could press STOP |
| Camera or program problem | the watchdog, as always |
| **Ctrl+C** on the computer | stops the car and ends the app |

Keep the phone's screen on during a run. **A person still stands next to the car:** when the WiFi is gone, no button works.
The page is not encrypted: use it only on your own or the car's WiFi.

## After the race: remove the two Windows settings
PowerShell as administrator:
```powershell
netsh interface portproxy delete v4tov4 listenport=8000 listenaddress=0.0.0.0
```
```powershell
Remove-NetFirewallRule -DisplayName "I2SE phone app"
```
