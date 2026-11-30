@echo off
chcp 65001 >nul
title Le Viet Tung - SkillAutoVeo | AI Video Studio (Port 8456)
cd /d "%~dp0"

set "PY_EXE=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not exist "%PY_EXE%" set "PY_EXE=%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
if not exist "%PY_EXE%" set "PY_EXE=python"

echo ========================================================================
echo   LE VIET TUNG - SKILLAUTOVEO — STANDALONE AI STUDIO (PORT 8456)
echo   - Python Engine    : %PY_EXE%
echo   - Web Studio URL   : http://127.0.0.1:8456
echo   - Extension Chrome : Extension Recapcha\LeVietTung_autoveo
echo ========================================================================

"%PY_EXE%" -u server.py --port 8456 --restart
pause
