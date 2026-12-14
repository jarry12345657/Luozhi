@echo off
cd /d "%~dp0"
echo Starting Luozhi...
echo.
kouscribe.exe
echo.
echo Luozhi exited with code %ERRORLEVEL%.
echo.
if exist kouscribe.log (
  echo ===== kouscribe.log =====
  type kouscribe.log
)
echo.
pause
