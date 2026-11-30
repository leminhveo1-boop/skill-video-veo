@echo off
chcp 65001 >nul
title Tao Bieu Tuong SkillAutoVeo Ra Man Hinh Desktop
cd /d "%~dp0"

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$WshShell = New-Object -ComObject WScript.Shell; " ^
  "$desktop = [Environment]::GetFolderPath('Desktop'); " ^
  "$projDir = (Get-Location).Path; " ^
  "$lnk1 = $WshShell.CreateShortcut((Join-Path $desktop 'SkillAutoVeo Studio.lnk')); " ^
  "$lnk1.TargetPath = 'C:\Windows\System32\wscript.exe'; " ^
  "$lnk1.Arguments = '\"' + $projDir + '\Chay_SkillAutoVeo_PC.vbs\"'; " ^
  "$lnk1.WorkingDirectory = $projDir; " ^
  "$lnk1.IconLocation = 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe,0'; " ^
  "$lnk1.Description = 'SkillAutoVeo Studio - Chay doc lap tren PC'; " ^
  "$lnk1.Save(); " ^
  "$lnk2 = $WshShell.CreateShortcut((Join-Path $desktop 'Quan Ly Tai Khoan Flow.lnk')); " ^
  "$lnk2.TargetPath = $projDir + '\Quan_Ly_Tai_Khoan_Flow.bat'; " ^
  "$lnk2.WorkingDirectory = $projDir; " ^
  "$lnk2.IconLocation = 'C:\Windows\System32\shell32.dll,44'; " ^
  "$lnk2.Save(); " ^
  "Write-Host 'Da tao thanh cong 2 bieu tuong ngoai man hinh Desktop!' -ForegroundColor Green"
pause
