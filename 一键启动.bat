@echo off
rem ==========================================================
rem  CS2 Playbook - one-click launcher (self-use build)
rem  Starts local bridge service, opens app window. No auth.
rem  Service exits by itself 60s after you close the window.
rem  NOTE: keep this file pure ASCII - see docs/DEV.md section 1.
rem ==========================================================
setlocal
cd /d "%~dp0"
set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"
set "PYW="

if defined KB_PYTHON if exist "%KB_PYTHON%" set "PYW=%KB_PYTHON%"
if not defined PYW for /f "delims=" %%P in ('where pythonw 2^>nul') do if not defined PYW set "PYW=%%P"
if not defined PYW if exist "%LocalAppData%\Programs\Python\Python312\pythonw.exe" set "PYW=%LocalAppData%\Programs\Python\Python312\pythonw.exe"
if not defined PYW if exist "%LocalAppData%\Programs\Python\Python311\pythonw.exe" set "PYW=%LocalAppData%\Programs\Python\Python311\pythonw.exe"
if not defined PYW if exist "%LocalAppData%\Programs\Python\Python310\pythonw.exe" set "PYW=%LocalAppData%\Programs\Python\Python310\pythonw.exe"

if not defined PYW (
  echo [ERR] Python not found. Install Python 3.10+ then retry.
  echo       winget install Python.Python.3.12
  pause
  exit /b 1
)

if exist "%ROOT%\.pb-bridge-port" del /q "%ROOT%\.pb-bridge-port" >nul 2>&1
if exist "%ROOT%\.pb-bridge-token" del /q "%ROOT%\.pb-bridge-token" >nul 2>&1

start "" "%PYW%" "%ROOT%\tools\pb_app.py" --root "%ROOT%" --idle-exit 60

set "PORT="
set "TOKEN="
rem wait up to ~10s for the bridge to write its port/token files
for /l %%i in (1,1,50) do (
  if not exist "%ROOT%\.pb-bridge-port" ping -n 1 -w 200 127.0.0.1 >nul
)
if exist "%ROOT%\.pb-bridge-port" (
  set /p PORT=<"%ROOT%\.pb-bridge-port"
)
if exist "%ROOT%\.pb-bridge-token" (
  set /p TOKEN=<"%ROOT%\.pb-bridge-token"
)

if not defined PORT (
  echo [ERR] Bridge service did not start. Check Python install.
  pause
  exit /b 1
)

set "BROWSER="
if exist "%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe" set "BROWSER=%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"
if not defined BROWSER if exist "%ProgramFiles%\Microsoft\Edge\Application\msedge.exe" set "BROWSER=%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"
if not defined BROWSER if exist "%ProgramFiles%\Google\Chrome\Application\chrome.exe" set "BROWSER=%ProgramFiles%\Google\Chrome\Application\chrome.exe"
if not defined BROWSER if exist "%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe" set "BROWSER=%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"

set "PAGEURL=file:///%ROOT:\=/%/index.html#pb-bridge=%PORT%:%TOKEN%"

if defined BROWSER (
  start "" "%BROWSER%" --app="%PAGEURL%" --user-data-dir="%LocalAppData%\CS2Playbook\browser" --no-first-run --no-default-browser-check --disable-features=msEdgeSidebarV2
) else (
  start "" "%PAGEURL%"
)

exit /b 0
