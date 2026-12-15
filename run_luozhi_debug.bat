@echo off
cd /d "%~dp0"
echo Starting Luozhi...
echo.
Luozhi.exe
echo.
echo Luozhi exited with code %ERRORLEVEL%.
echo.
if exist luozhi.log (
  echo ===== luozhi.log =====
  type luozhi.log
)
echo.
pause
