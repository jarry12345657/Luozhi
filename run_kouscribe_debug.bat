@echo off
cd /d "%~dp0"
echo Starting KouScribe...
echo.
kouscribe.exe
echo.
echo KouScribe exited with code %ERRORLEVEL%.
echo.
if exist kouscribe.log (
  echo ===== kouscribe.log =====
  type kouscribe.log
)
echo.
pause
