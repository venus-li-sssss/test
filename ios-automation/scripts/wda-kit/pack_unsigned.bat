@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
call config.bat >nul

echo.
echo ==== pack unsigned ipa ====
echo APP    %APP_DIR%\%APP_NAME%
echo OUTPUT %OUT_UNSIGNED%
echo.

if not exist "%APP_DIR%\%APP_NAME%" (
  echo [ERROR] package not found
  pause
  exit /b 1
)

python pack_unsigned.py "%APP_DIR%\%APP_NAME%" "%OUT_UNSIGNED%"
if errorlevel 1 (
  echo.
  echo [ERROR] pack failed
  pause
  exit /b 1
)

echo.
echo Next:
echo   1. open %OUT_UNSIGNED% in Sideloadly
echo   2. sign in with your Apple ID, set bundle id to %BUNDLE_ID%
echo   3. trust the cert on the phone, then run start_wda.bat
echo.
pause
exit /b 0