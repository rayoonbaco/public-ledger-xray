@echo off
cd /d "%~dp0"
start "Public Ledger server" cmd /k py -3 server.py
timeout /t 2 /nobreak >nul
start "" http://127.0.0.1:8765/
