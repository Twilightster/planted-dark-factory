@echo off
if not defined NH_MIN (set NH_MIN=1 & start "Run helper c10 (Claude) - keep open" /min cmd /c "%~f0" & exit /b)
title Run helper c10 (Claude) - keep open
cd /d "%~dp0"
set "PATH=%LOCALAPPDATA%\Programs\jam\bin;%PATH%"
set PYTHONIOENCODING=utf-8
set "PY=C:\Users\HP\Desktop\df26\starfield-buildathon-2026\.venv\Scripts\python.exe"
set "W=%~dp0"
echo %date% %time% helper started > "%W%helper-c10.log"
:loop
if exist "%W%HSTOP13.flag" goto end
if exist "%W%DIAG13.flag" (
  del "%W%DIAG13.flag"
  band room messages 3b83359b-dc01-4f91-a3b3-744a140d58eb > "%W%diag-c10-msgs.txt" 2>&1
  echo %date% %time% diag done >> "%W%helper-c10.log"
)
if exist "%W%CTX13.flag" (
  del "%W%CTX13.flag"
  "%PY%" "%W%ctxcheck.py" C--Users-HP-Desktop-df26-c10-result-c10 > "%W%ctx-c10.txt" 2>&1
  echo %date% %time% ctx done >> "%W%helper-c10.log"
)
timeout /t 30 /nobreak > nul
goto loop
:end
echo %date% %time% helper stopped >> "%W%helper-c10.log"
