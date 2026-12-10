@echo off
rem v1.51: make this PC the PRIMARY (places orders). Check the other machine is stopped first.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0to_role.ps1" -Role primary
pause
