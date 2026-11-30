@echo off
chcp 65001 >nul
title Quan Ly & Dang Nhap Tai Khoan Google Flow (Python Tool)
cd /d "%~dp0"

set "PY_EXE=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not exist "%PY_EXE%" set "PY_EXE=%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
if not exist "%PY_EXE%" set "PY_EXE=python"

"%PY_EXE%" -u flow_account_gui.py
if errorlevel 1 pause
