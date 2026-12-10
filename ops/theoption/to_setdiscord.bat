@echo off
rem v1.51: enter Discord webhook URL (hidden input) and send one test message. No trading.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0to_setdiscord.ps1"
pause
