@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================
echo   CAI DAT PHAN MEM GIAM SAT SAN CAU
echo ============================================

REM Phai giai nen truoc, khong chay thang trong file ZIP
if not exist "%~dp0requirements.txt" goto chuagiainen
echo "%~dp0" | find /i "\Temp\" >nul && goto chuagiainen

REM Tim Python THAT (bo qua loi tat gia "python" cua Microsoft Store)
set PY=
py -3 -c "import sys" >nul 2>nul && set "PY=py -3"
if not defined PY (
  python -c "import sys" >nul 2>nul && set "PY=python"
)
if not defined PY (
  echo Chua co Python. Dang cai Python 3.12 bang winget...
  winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements
  if errorlevel 1 (
    echo.
    echo Khong tu cai duoc Python. Hay cai bang tay:
    echo   1. Vao https://www.python.org/downloads/ bam "Download Python 3.12"
    echo   2. Khi cai, NHO TICH o "Add python.exe to PATH" roi bam Install Now
    echo   3. Cai xong, chay lai cai-dat.bat
    start https://www.python.org/downloads/
    pause
    exit /b
  )
  echo.
  echo Cai Python xong. Hay DONG cua so nay va chay lai cai-dat.bat
  pause
  exit /b
)
echo Dung Python: %PY%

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
exit /b

:chuagiainen
echo.
echo *** BAN DANG CHAY TU BEN TRONG FILE ZIP ***
echo Hay lam nhu sau:
echo   1. Dong cua so nay.
echo   2. Chuot phai vao file ZIP, chon "Extract All..." (Giai nen tat ca).
echo   3. Giai nen vao thu muc ngan, vi du C:\gs
echo   4. Mo thu muc vua giai nen va chay cai-dat.bat o trong do.
pause
