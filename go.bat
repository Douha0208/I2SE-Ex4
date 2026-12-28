@echo off
rem Track-day helper for Windows PowerShell (go.sh is the same for Ubuntu / WSL).
cd /d "%~dp0"
set PY=.venv\Scripts\python.exe
if not exist %PY% set PY=C:\I2SE-Ex4\.venv\Scripts\python.exe
if "%1"=="review" goto noguard
if "%1"=="set" goto config
if "%1"=="ready" goto config
if "%1"=="config" goto config
if "%1"=="test" (
  %PY% -m unittest discover -s tests
  exit /b
)
if defined NOGUARD goto run
netsh wlan show interfaces | findstr "FPV" >nul
if errorlevel 1 (
  echo NOT ON THE CAR WIFI. Connect to the FPV network, then run it again.
  exit /b 1
)
:run
if "%1"=="look" (
  %PY% src\drive_car.py --dry-run --show --seconds %2 %3 %4 %5 %6 %7 %8 %9
  exit /b
)
if "%1"=="drive" (
  %PY% src\drive_car.py --show --seconds %2 --max-speed %3 %4 %5 %6 %7 %8 %9
  exit /b
)
if "%1"=="race" (
  setlocal
  set FAST_VIDEO=1
  echo RACE: 60 seconds, highest speed 50 percent. Click the camera window: ENTER = start line crossed, SPACE = stop.
  %PY% src\drive_car.py --show --seconds 60 --max-speed 50 %2 %3 %4 %5 %6 %7 %8 %9
  echo Now write down what you SAW:  .\go review --laps N --off N --note "..."
  exit /b
)
if "%1"=="general" (
  setlocal
  set FAST_VIDEO=1
  set I2SE_CONFIG=config_general.json
  echo GENERAL controller: 60 seconds, highest speed %2 percent. Click the camera window: ENTER = start line crossed, SPACE = stop.
  %PY% src\drive_car.py --show --seconds 60 --max-speed %2 %3 %4 %5 %6 %7 %8 %9
  exit /b
)
if "%1"=="phone" (
  %PY% src\web_app.py %2 %3 %4 %5 %6 %7 %8 %9
  exit /b
)
if "%1"=="check" (
  %PY% src\hw_check.py camera --no-clicks
  exit /b
)
if "%1"=="straight" (
  %PY% src\hw_check.py pulse --speed 40 --seconds 2
  exit /b
)
for %%c in (camera steering stops throttle delay pulse) do if "%1"=="%%c" (
  %PY% src\hw_check.py %*
  exit /b
)
echo Use: .\go general SPEED, race, check, steering, stops, throttle, straight, delay, pulse, look SECONDS, drive SECONDS SPEED, phone,
echo      review, set NAME VALUE, ready, config, test
exit /b 1
:noguard
shift
%PY% src\review_run.py %1 %2 %3 %4 %5 %6 %7 %8 %9
exit /b
:config
if "%1"=="config" (%PY% src\config.py) else (%PY% src\config.py %*)
