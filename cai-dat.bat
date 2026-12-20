@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================
echo   CAI DAT PHAN MEM GIAM SAT SAN CAU
echo ============================================

set PY=
where py >nul 2>nul && set PY=py -3
if not defined PY (
  where python >nul 2>nul && set PY=python
)
if not defined PY (
  echo Chua co Python. Dang cai Python 3.12 bang winget...
  winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
  echo.
  echo Cai Python xong. Hay DONG cua so nay va chay lai cai-dat.bat
  pause
  exit /b
)

if not exist .venv (
  echo Dang tao moi truong Python...
  %PY% -m venv .venv || goto loi
)
echo Dang tai thu vien AI (lan dau mat 5-15 phut tuy mang)...
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -r requirements.txt || goto loi

if not exist cau-hinh.yaml copy cau-hinh.mau.yaml cau-hinh.yaml >nul

echo.
echo ============================================
echo   CAI DAT XONG! Chay file chay.bat de bat dau.
echo ============================================
pause
exit /b

:loi
echo.
echo *** CO LOI KHI CAI DAT. Chup man hinh nay gui lai de duoc ho tro. ***
pause
