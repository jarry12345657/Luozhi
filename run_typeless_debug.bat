@echo off
cd /d "%~dp0"
echo Starting typeless-lite...
echo.
typeless-lite.exe
echo.
echo typeless-lite exited with code %ERRORLEVEL%.
echo.
if exist typeless-lite.log (
  echo ===== typeless-lite.log =====
  type typeless-lite.log
)
echo.
pause
