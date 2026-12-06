@echo off
setlocal
cd /d "%~dp0"
call "%~dp0Ambiente.bat"
if errorlevel 1 goto falha
"%MULTICLEAN_PYTHON%" -c "import vlc, webview, pystray, PIL, qrcode" >nul 2>&1
if errorlevel 1 (
 echo Preparando o MultiClean para o primeiro uso...
 call "%~dp0Instalar.bat" --sem-pausa
 if errorlevel 1 goto falha
 call "%~dp0Ambiente.bat"
 if errorlevel 1 goto falha
)
for %%P in ("%MULTICLEAN_PYTHON%") do set "MULTICLEAN_PYTHONW=%%~dpPpythonw.exe"
if exist "%MULTICLEAN_PYTHONW%" (
 start "" "%MULTICLEAN_PYTHONW%" "%~dp0flowlink.py"
) else (
 "%MULTICLEAN_PYTHON%" "%~dp0flowlink.py"
 if errorlevel 1 goto falha
)
exit /b 0
:falha
echo Nao foi possivel iniciar. Consulte LEIA-ME.txt ou execute Diagnostico.bat.
pause
exit /b 1
