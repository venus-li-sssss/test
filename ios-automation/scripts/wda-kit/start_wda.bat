@echo off
setlocal enabledelayedexpansion
chcp 65001 >nul
cd /d "%~dp0"
call config.bat >nul

if "%UDID%"=="00008110-0000000000000000" (
  echo [ERROR] edit UDID in config.bat first
  echo         run: tidevice list
  pause
  exit /b 1
)

echo.
echo ==== start WDA ====
echo UDID       %UDID%
echo BUNDLE ID  %BUNDLE_ID%
echo PORT       %PORT%
echo.

echo [1/3] devices:
tidevice list
echo.

echo [2/3] mounting developer disk image ...
%PMD3% mounter auto-mount
echo.

echo [3/3] launching WDA in a separate window ...
start "WDA" cmd /k "tidevice --udid %UDID% xctest -B %BUNDLE_ID% -e USB_PORT:%PORT%"

echo waiting 10s ...
timeout /t 10 >nul

echo.
echo ==== health check ====
curl -s http://127.0.0.1:%PORT%/status
echo.
echo.
echo JSON with "state":"success" means WDA is running.
echo Otherwise read the error in the "WDA" window.
echo.
pause
exit /b 0