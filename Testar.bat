@echo off
setlocal
cd /d "%~dp0"
call "%~dp0Ambiente.bat"
if errorlevel 1 goto fim
"%MULTICLEAN_PYTHON%" -m unittest discover -p "teste_*.py" -v
:fim
pause
