@echo off
cd /d "%~dp0"
start "Factory watch c10 - keep open" /min cmd /c "%~dp000-0k-5-watch.bat"
call "%~dp000-0k-6-helper.bat"
call "%~dp000-0k-6b-helper2.bat"
