@echo off
rem Track-day helper.  .\go look 60  |  .\go drive 3 40  |  .\go phone  |  .\go throttle  |  .\go straight  |  .\go review --laps 1 --off 0
cd /d "%~dp0"
set PY=C:\I2SE-Ex4\.venv\Scripts\python.exe
if "%1"=="review" goto review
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
if "%1"=="phone" (
  %PY% src\web_app.py %2 %3 %4 %5 %6 %7 %8 %9
  exit /b
)
if "%1"=="throttle" (
  %PY% src\hw_check.py throttle
  exit /b
)
if "%1"=="straight" (
  %PY% src\hw_check.py pulse --speed 40 --seconds 2
  exit /b
)
echo Use: look SECONDS, drive SECONDS SPEED, phone, throttle, straight, review
exit /b 1
:review
shift
%PY% src\review_run.py %1 %2 %3 %4 %5 %6 %7 %8 %9
