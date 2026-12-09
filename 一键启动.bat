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

rem Cleanup: only drop the port file. The token file is KEPT on purpose -
rem it is the stable secret, so that F5 refresh / reopening the window can
rem reconnect to the same service instead of falling back to browser auth.
if exist "%ROOT%\.pb-bridge-port" del /q "%ROOT%\.pb-bridge-port" >nul 2>&1

rem I57: kill any stale bridge process before starting. A wedged instance holding a
rem different token would otherwise leave the page stuck on "reconnect" forever.
powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name='pythonw.exe' or Name='python.exe'\" | Where-Object { $_.CommandLine -like '*pb_app.py*' } | ForEach-Object { try { Stop-Process -Id $_.ProcessId -Force -ErrorAction Stop } catch { } }" >nul 2>&1
ping -n 2 -w 250 127.0.0.1 >nul 2>&1

rem Start the service.
start "" "%PYW%" "%ROOT%\tools\pb_app.py" --root "%ROOT%" --idle-exit 0

set "PORT="
set "TOKEN="
rem Wait for the bridge to write its port file (up to ~15s), then read it.
rem Plain goto-loop: no delayed expansion, no set /p inside a block
rem (that combination silently yields empty values under cmd.exe).
set "_wait=0"
:wait_port
if exist "%ROOT%\.pb-bridge-port" goto have_port
set /a _wait+=1
if %_wait% GEQ 60 goto no_port
rem 250ms per iteration (ping gives us a sleep; its output is discarded)
ping -n 2 -w 250 127.0.0.1 >nul 2>&1
goto wait_port

:have_port
rem file may still be flushing - retry the read a few times
set "_read=0"
:read_port
set /p PORT=<"%ROOT%\.pb-bridge-port"
if defined PORT goto read_token
set /a _read+=1
if %_read% GEQ 20 goto no_port
ping -n 2 -w 250 127.0.0.1 >nul 2>&1
goto read_port

:read_token
if exist "%ROOT%\.pb-bridge-token" set /p TOKEN=<"%ROOT%\.pb-bridge-token"
if not defined TOKEN goto no_port
goto launch

:no_port
echo [ERR] Bridge service did not start. Check Python install.
echo       Python 3.10+ is required (winget install Python.Python.3.12).
pause
exit /b 1

:launch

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
