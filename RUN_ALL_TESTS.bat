@echo off
cd /d "%~dp0"
setlocal
set PYTHONUTF8=1
echo Full tests require Playwright and a Chromium browser installed.
py -3 -m unittest -v test_monitor test_site test_map test_public_mode
pause
endlocal