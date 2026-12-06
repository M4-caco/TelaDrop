@echo off
setlocal
cd /d "%~dp0"
call "%~dp0Ambiente.bat"
if errorlevel 1 goto fim
"%MULTICLEAN_PYTHON%" "%~dp0flowlink.py"
:fim
pause
