@echo off
setlocal enabledelayedexpansion
chcp 65001 >nul
cd /d "%~dp0"
call config.bat >nul

echo ============================================
echo   WDA preflight
echo ============================================
echo.

echo [tools]
where python.exe   >nul 2>&1 && echo   OK   python.exe   || echo   MISS python.exe
where node.exe     >nul 2>&1 && echo   OK   node.exe     || echo   MISS node.exe
where tidevice.exe >nul 2>&1 && echo   OK   tidevice.exe || echo   MISS tidevice.exe

if exist "%ZSIGN%" (
  echo   OK   %ZSIGN%
  "%ZSIGN%" --version
) else (
  echo   MISS %ZSIGN%
)

echo.
echo [pymobiledevice3]
%PMD3% --help >nul 2>&1 && echo   OK   %PMD3% || echo   MISS %PMD3%

echo.
echo [device]
tidevice list

echo.
echo [package]
if exist "%APP_DIR%\%APP_NAME%" (
  echo   OK   %APP_DIR%\%APP_NAME%
) else (
  echo   MISS %APP_DIR%\%APP_NAME%
)

if exist "%APP_DIR%\%APP_NAME%\Frameworks" (
  dir /b "%APP_DIR%\%APP_NAME%\Frameworks" | findstr /b /i "XC" >nul 2>&1
  if errorlevel 1 (
    echo   OK   no XC* frameworks
  ) else (
    echo   WARN XC* frameworks found, sign_wda.bat will remove them
  )
) else (
  echo   OK   no Frameworks folder
)

echo.
echo [bundle id]
echo   in package:
python -c "import plistlib;print(plistlib.load(open(r'%APP_DIR%\%APP_NAME%\Info.plist','rb')).get('CFBundleIdentifier'))" 2>nul
echo   target   : %BUNDLE_ID%

echo.
echo [signing route]
if exist "%P12%" (
  if exist "%PROV%" (
    echo   OK   %P12% + %PROV%  -^> PAID route: run sign_wda.bat
  ) else (
    echo   WARN p12 found but %PROV% missing - paid route incomplete, see doc 3.2
  )
) else (
  echo   WARN free Apple ID route -^> run pack_unsigned.bat, then sign+install with Sideloadly
)

echo.
echo [manual switches on the phone - check by hand]
echo   1. Settings - Privacy and Security - Developer Mode : ON
echo   2. Settings - Developer - Enable UI Automation      : ON
echo   3. Settings - General - VPN and Device Management   : trust your cert
echo.

pause
exit /b 0