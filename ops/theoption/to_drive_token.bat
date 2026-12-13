@echo off
rem v1.53: (home PC) sign in to Google once in this PC's browser and save a Drive token file for the cloud server. No trading.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0to_drive_token.ps1"
pause
