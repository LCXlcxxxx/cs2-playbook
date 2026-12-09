@echo off
rem ==========================================================
rem  CS2 Playbook - one-click launcher (self-use build)
rem
rem  Prefers the desktop exe (CS2道具速查.exe) when present - it runs as a
rem  tray app and keeps serving after you close the window; double-click it
rem  again to reopen. Falls back to the Python bridge if the exe is missing.
rem  NOTE: keep this file pure ASCII - see docs/DEV.md section 1.
rem ==========================================================
setlocal
cd /d "%~dp0"
set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"

rem ---- Preferred path: the packaged tray exe ----
if exist "%ROOT%\CS2道具速查.exe" (
  start "" "%ROOT%\CS2道具速查.exe"
  exit /b 0
)
if exist "%ROOT%\dist\CS2道具速查.exe" (
  start "" "%ROOT%\dist\CS2道具速查.exe"
  exit /b 0
)

rem ---- Fallback: run the Python bridge directly ----
set "PYW="

if defined KB_PYTHON if exist "%KB_PYTHON%" set "PYW=%KB_PYTHON%"
if not defined PYW for /f "delims=" %%P in ('where pythonw 2^>nul') do if not defined PYW set "PYW=%%P"
if not defined PYW if exist "%LocalAppData%\Programs\Python\Python312\pythonw.exe" set "PYW=%LocalAppData%\Programs\Python\Python312\pythonw.exe"
if not defined PYW if exist "%LocalAppData%\Programs\Python\Python311\pythonw.exe" set "PYW=%LocalAppData%\Programs\Python\Python311\pythonw.exe"
if not defined PYW if exist "%LocalAppData%\Programs\Python\Python310\pythonw.exe" set "PYW=%LocalAppData%\Programs\Python\Python310\pythonw.exe"

if not defined PYW (
  echo [ERR] Neither CS2道具速查.exe nor Python was found.
  echo       Put the exe next to this file, or install Python 3.10+.
  pause
  exit /b 1
)
