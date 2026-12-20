@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Giam sat san cau
if not exist .venv (
  echo Chua cai dat. Hay chay cai-dat.bat truoc.
  pause
  exit /b
)
set PYTHONIOENCODING=utf-8
:lap
.venv\Scripts\python -m giamsat
echo Phan mem bi dung, tu khoi dong lai sau 10 giay... (dong cua so de thoat han)
timeout /t 10 >nul
set GIAMSAT_NO_BROWSER=1
goto lap
