#!/usr/bin/env bash
# Track-day helper for Ubuntu / WSL (go.bat is the same for Windows PowerShell).
cd "$(dirname "$0")" || exit 1
PY=.venv/bin/python
[ -x $PY ] || { echo "No .venv here. Install first: see docs/HANDOFF.md"; exit 1; }
NETSH=$(command -v netsh.exe || echo /mnt/c/Windows/System32/netsh.exe)

on_car_wifi() {
  [ -n "$NOGUARD" ] && return 0                       # only for tests without a car
  local wifi
  if [ -x "$NETSH" ]; then                            # WSL uses the WiFi of Windows
    if wifi=$("$NETSH" wlan show interfaces 2>/dev/null) && [ -n "$wifi" ]; then grep -q FPV <<<"$wifi"
    else timeout 4 bash -c '</dev/tcp/172.16.11.1/554' 2>/dev/null; fi   # Windows programs do not start: ask the car itself
  else nmcli -t -f active,ssid dev wifi 2>/dev/null | grep -q '^yes:FPV'; fi  # real Ubuntu
}
need_car() { on_car_wifi || { echo "NOT ON THE CAR WIFI. Connect to the FPV network, then run it again."; exit 1; }; }

window() {   # window SECONDS: can we open a window (it is needed for the SPACE stop)? With seconds: also try the key
  $PY - "${1:-0}" <<'EOF'
import sys, time, cv2, numpy as np
wait, img = float(sys.argv[1]), np.zeros((160, 640, 3), np.uint8)
cv2.putText(img, "click here, then press SPACE", (15, 90), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 255), 2)
end, found = time.monotonic() + wait, False
while True:
    cv2.imshow("window test", img)
    found = found or cv2.waitKey(50) & 0xFF == ord(" ")
    if found or time.monotonic() > end:
        break
cv2.destroyAllWindows()
if wait:
    print("OK: SPACE arrived" if found else "FAILED: no SPACE arrived")
    raise SystemExit(not found)
EOF
}
need_window() {
  window >/dev/null 2>&1 && return 0
  echo "NO WINDOW can be opened, so SPACE could not stop the car. Not started. Install:"
  echo "  sudo apt install -y libsm6 libice6 libgl1 libglib2.0-0 libxkbcommon-x11-0 libfontconfig1"
  exit 1
}

cmd=$1; shift
case "$cmd" in
  check)                                              # nothing moves
    need_car
    if timeout 4 bash -c '</dev/tcp/172.16.11.1/554' 2>/dev/null; then echo "OK: the camera port answers"
    else echo "FAILED: 172.16.11.1:554 does not answer"; exit 1; fi
    $PY src/hw_check.py camera --no-clicks ;;
  window) window 15 ;;
  camera|steering|stops|throttle|delay|pulse) need_car; need_window; $PY src/hw_check.py "$cmd" "$@" ;;
  straight) need_car; need_window; $PY src/hw_check.py pulse --speed 40 --seconds 2 "$@" ;;
  wifilost)                                           # WHEELS IN THE AIR: starts without a question
    need_car; need_window
    ( sleep 7; if [ -x "$NETSH" ]; then "$NETSH" wlan disconnect; else nmcli radio wifi off; fi ) >/dev/null 2>&1 &
    echo | $PY src/hw_check.py pulse --speed 40 --seconds 10 ;;
  look)  need_car; need_window; $PY src/drive_car.py --dry-run --show --seconds "${1:-60}" "${@:2}" ;;
  drive)
    [ $# -ge 2 ] || { echo "Use: ./go.sh drive SECONDS SPEED"; exit 1; }
    need_car; need_window; $PY src/drive_car.py --show --seconds "$1" --max-speed "$2" "${@:3}" ;;
  race)                                               # the official minute: 60 s, same settings as our good laps
    need_car; need_window
    echo "RACE: 60 seconds, highest speed 50%. Click the camera window: ENTER = start line crossed, SPACE = stop."
    FAST_VIDEO=1 $PY src/drive_car.py --show --seconds 60 --max-speed 50 "$@"
    echo "Now write down what you SAW:  ./go.sh review --laps N --off N --note \"...\"" ;;
  general)                                            # unknown track: config_general.json; the speed is the limit in %
    need_car; need_window
    echo "GENERAL controller: 60 seconds, highest speed ${1:-30}%. Click the camera window: ENTER = start line crossed, SPACE = stop."
    I2SE_CONFIG=config_general.json FAST_VIDEO=1 $PY src/drive_car.py --show --seconds 60 --max-speed "${1:-30}" "${@:2}" ;;
  phone)
    if [ -x "$NETSH" ]; then
      echo "WSL: the address printed below may not work from the phone. See 'Phone app' in docs/HANDOFF_24DEC.md."
      echo "Addresses of this computer in Windows:"; "${NETSH%netsh.exe}ipconfig.exe" | grep -a IPv4
    fi
    need_car; $PY src/web_app.py "$@" ;;
  review) $PY src/review_run.py "$@" ;;
  set|ready) $PY src/config.py "$cmd" "$@" ;;
  config) $PY src/config.py ;;
  test) $PY -m unittest discover -s tests ;;
  *) echo "Use: ./go.sh check | window | steering | stops | wifilost | throttle | straight | delay | pulse ..."
     echo "              race | general SPEED | look SECONDS | drive SECONDS SPEED | phone | review ... | set NAME VALUE | ready | config | test"; exit 1 ;;
esac
