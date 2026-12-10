@echo off
rem v1.51: make this PC the STANDBY (no orders; checks and notifications only).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0to_role.ps1" -Role standby
pause
