@echo off
cd /d "%~dp0"
echo Tao loi tat de phan mem tu chay khi bat may...
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Startup')+'\Giam sat san cau.lnk'); $s.TargetPath='%~dp0chay.bat'; $s.WorkingDirectory='%~dp0'; $s.WindowStyle=7; $s.Save()"
echo Xong! Tu lan bat may sau, phan mem se tu chay.
pause
