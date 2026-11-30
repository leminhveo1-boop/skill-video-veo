@echo off
chcp 65001 >nul
title Khoi Dong Lai SkillAutoVeo Server (Port 8456)
cd /d "%~dp0"

set "PY_EXE=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not exist "%PY_EXE%" set "PY_EXE=%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
if not exist "%PY_EXE%" set "PY_EXE=python"

echo Dang khoi dong lai SkillAutoVeo Server tren cong 8456...
"%PY_EXE%" -u server.py --port 8456 --restart
pause
