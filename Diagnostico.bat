@echo off
setlocal
cd /d "%~dp0"
call "%~dp0Ambiente.bat"
if errorlevel 1 goto fim
"%TELADROP_PYTHON%" "%~dp0teladrop.py"
:fim
pause
