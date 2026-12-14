@echo off
setlocal enabledelayedexpansion
chcp 65001 >nul
cd /d "%~dp0"
call config.bat >nul

echo.
echo ==== WDA sign ====
echo APP        %APP_DIR%\%APP_NAME%
echo P12        %P12%
echo PROVISION  %PROV%
echo BUNDLE ID  %BUNDLE_ID%
echo OUTPUT     %OUT%
echo.

if not exist "%APP_DIR%\%APP_NAME%" (echo [ERROR] package not found & goto :fail)
if not exist "%P12%"  (echo [ERROR] p12 not found & goto :fail)
if not exist "%PROV%" (echo [ERROR] mobileprovision not found & goto :fail)
if not exist "%ZSIGN%" (echo [ERROR] zsign not found at %ZSIGN% & goto :fail)

echo [1/4] preparing Payload ...
if exist "_wda_work" rd /s /q "_wda_work"
mkdir "_wda_work\Payload" 2>nul
xcopy /E /I /Q /Y "%APP_DIR%\%APP_NAME%" "_wda_work\Payload\%APP_NAME%" >nul
if errorlevel 1 (echo [ERROR] copy failed & goto :fail)

echo [2/4] removing embedded XCTest frameworks ...
set "FW=_wda_work\Payload\%APP_NAME%\Frameworks"
if exist "%FW%" (
  for /d %%D in ("%FW%\XC*.framework") do (
    echo       remove %%~nxD
    rd /s /q "%%D"
  )
) else (
  echo       none
)

echo [3/4] signing ...
"%ZSIGN%" -f -k "%P12%" -p "%P12PASS%" -m "%PROV%" -b "%BUNDLE_ID%" -o "%OUT%" "_wda_work\Payload"
if errorlevel 1 (echo [ERROR] zsign failed - check p12 password and profile & goto :fail)

echo [4/4] verifying ...
if not exist "%OUT%" (echo [ERROR] output missing & goto :fail)

echo.
echo OK: %OUT%
echo.
echo frameworks left in package:
if exist "%FW%" dir /b "%FW%"
echo.
echo next:
echo   %PMD3% mounter auto-mount
echo   %PMD3% install %OUT%
echo   start_wda.bat
echo.
pause
exit /b 0

:fail
echo.
echo FAILED
pause
exit /b 1