@echo off
title Launch ULTRON Desktop
cd /d "%~dp0"
start "" "%~dp0apps\desktop\dist\ULTRON.exe"
start msedge.exe --app=http://127.0.0.1:3000 --start-maximized
exit
