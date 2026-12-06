@echo off
setlocal
cd /d "%~dp0"
call "%~dp0Ambiente.bat"
if errorlevel 1 goto falha
"%TELADROP_PYTHON%" -c "import vlc, webview, pystray, PIL, qrcode" >nul 2>&1
if errorlevel 1 (
 echo Preparando o TelaDrop para o primeiro uso...
 call "%~dp0Instalar.bat" --sem-pausa
 if errorlevel 1 goto falha
 call "%~dp0Ambiente.bat"
 if errorlevel 1 goto falha
)
for %%P in ("%TELADROP_PYTHON%") do set "TELADROP_PYTHONW=%%~dpPpythonw.exe"
if exist "%TELADROP_PYTHONW%" (
 start "" "%TELADROP_PYTHONW%" "%~dp0teladrop.py"
) else (
 "%TELADROP_PYTHON%" "%~dp0teladrop.py"
 if errorlevel 1 goto falha
)
exit /b 0
:falha
echo Nao foi possivel iniciar. Consulte LEIA-ME.txt ou execute Diagnostico.bat.
pause
exit /b 1
