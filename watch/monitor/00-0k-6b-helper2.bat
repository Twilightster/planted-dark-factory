@echo off
if not defined NH2_MIN (set NH2_MIN=1 & start "Run helper2 c10 (Claude) - keep open" /min cmd /c "%~f0" & exit /b)
title Run helper2 c10 (Claude) - keep open
cd /d "%~dp0"
set "PATH=%LOCALAPPDATA%\Programs\jam\bin;%PATH%"
set PYTHONIOENCODING=utf-8
set "PY=C:\Users\HP\Desktop\df26\starfield-buildathon-2026\.venv\Scripts\python.exe"
set "W=%~dp0"
echo %date% %time% helper2 started > "%W%helper2-c10.log"
:loop
if exist "%W%HSTOP13.flag" goto end
if exist "%W%SCAN13.flag" (
  del "%W%SCAN13.flag"
  "%PY%" "%W%c10scan.py" > "%W%c10scan-out.txt" 2>&1
  echo %date% %time% scan done >> "%W%helper2-c10.log"
)
timeout /t 20 /nobreak > nul
goto loop
:end
echo %date% %time% helper2 stopped >> "%W%helper2-c10.log"
