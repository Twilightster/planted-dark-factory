@echo off
setlocal enabledelayedexpansion
set PATH=%LOCALAPPDATA%\Programs\jam\bin;%PATH%
set W=C:\Users\HP\Desktop\dark-factory-team\watch
set O=%~dp0room-c10-out.txt
if exist "%O%" exit /b 1
echo === %date% %time% > "%O%"
band room list > "%W%\rooms-now.txt" 2>&1
set NEW=
for /f "tokens=1" %%a in ('findstr /v /g:"%W%\rooms-before-c10.txt" "%W%\rooms-now.txt"') do set NEW=%%a
echo NEW=!NEW! >> "%O%"
if "!NEW!"=="" (echo no new room >> "%O%" & echo done >> "%O%" & exit /b 1)
band room rename !NEW! "Exposure c10" >> "%O%" 2>&1
band room participants !NEW! >> "%O%" 2>&1
echo --- leftover processes >> "%O%"
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^(python[0-9.]*|pythonw|py|uvicorn|bash|sh|timeout|curl|docker)\.exe$' } | ForEach-Object { $c = [string]$_.CommandLine; if ($c.Length -gt 200) { $c = $c.Substring(0,200) }; '{0}|{1}|{2}|{3}|{4}' -f $_.ProcessId,$_.ParentProcessId,$_.Name,$_.CreationDate.ToString('HH:mm:ss'),$c }" >> "%O%" 2>&1
echo --- docker ps >> "%O%"
docker ps --format "{{.ID}}|{{.Image}}|{{.Names}}|{{.Status}}|{{.Ports}}" >> "%O%" 2>&1
echo done >> "%O%"
