@echo off
rem Resolve the interpreter without relying on pythonw.exe being on PATH.
set "MULTICLEAN_PYTHON="
if exist "%~dp0.venv\Scripts\python.exe" (
 set "MULTICLEAN_PYTHON=%~dp0.venv\Scripts\python.exe"
 exit /b 0
)
for /f "delims=" %%P in ('py -3 -c "import sys; print(sys.executable)" 2^>nul') do set "MULTICLEAN_PYTHON=%%P"
if not defined MULTICLEAN_PYTHON for /f "delims=" %%P in ('python -c "import sys; print(sys.executable)" 2^>nul') do set "MULTICLEAN_PYTHON=%%P"
if not defined MULTICLEAN_PYTHON (
 echo Python nao foi encontrado. Instale Python 3.11 ou mais recente, 64 bits.
 echo https://www.python.org/downloads/windows/
 exit /b 1
)
"%MULTICLEAN_PYTHON%" -c "import struct; assert struct.calcsize('P') == 8" >nul 2>&1
if errorlevel 1 (
 echo O MultiClean precisa do Python de 64 bits.
 exit /b 1
)
exit /b 0
