@echo off
title Factory watch (Exposure c10) - keep this window open
cd /d "%~dp0"
set "PATH=%LOCALAPPDATA%\Programs\jam\bin;%PATH%"
set PYTHONIOENCODING=utf-8
if exist "%~dp0STOP" del "%~dp0STOP"
set ROOM=3b83359b-dc01-4f91-a3b3-744a140d58eb
set "PYW=%LOCALAPPDATA%\Programs\Python\Python313\pythonw.exe"
:loop
"%PYW%" factory_watch_v12.py --room %ROOM% --repo C:\Users\HP\Desktop\df26\c10\result-c10 --seats lead-c10,spec-tester-c10,builder-c10,reviewer-c10 --lead lead-c10 --sender timekeeper --quiet 12 --escalate 15 --commit-stall 60 --silent-nudge 45 --log "%~dp0c10-watch.log"
echo %date% %time% pythonw exited with code %errorlevel% >> "%~dp0c10-watch-stderr.txt"
if exist "%~dp0STOP" goto end
timeout /t 10 /nobreak > nul
goto loop
:end
