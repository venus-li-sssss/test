@echo off
REM =====================================================================
REM  Single source of truth. Edit ONLY this file.
REM  All other scripts call this one.
REM =====================================================================

REM ---------- device ----------
set "UDID=00008150-000205A4367B401C"

REM ---------- paths, relative to this folder ----------
set "APP_DIR=wda"
set "APP_NAME=WebDriverAgentRunner-Runner.app"
set "ZSIGN=zsign\zsign.exe"
set "P12=certs\dev.p12"
set "P12PASS=CHANGE_ME"
set "PROV=certs\dev.mobileprovision"

REM ---------- identity ----------
REM must end with .xctrunner
set "BUNDLE_ID=com.yourname.WebDriverAgentRunner.xctrunner"
set "PORT=8100"
set "OUT=%APP_DIR%\WDA.ipa"
set "OUT_UNSIGNED=%APP_DIR%\WDA-unsigned.ipa"

REM ---------- pymobiledevice3 launcher ----------
REM if it lives inside a venv wrapper, override here, e.g.
REM set "PMD3=python scripts\pmd3.py"
set "PMD3=C:\Users\venus.li\AppData\Local\hermes\hermes-agent\venv\Scripts\python.exe -m pymobiledevice3"

REM ---------- done ----------
exit /b 0