@echo off
setlocal
cd /d "%~dp0"
call "%~dp0Ambiente.bat"
if errorlevel 1 goto falha
if not exist "%~dp0.venv\Scripts\python.exe" (
 "%MULTICLEAN_PYTHON%" -m venv "%~dp0.venv"
 if errorlevel 1 goto falha
)
"%~dp0.venv\Scripts\python.exe" -m pip install -r "%~dp0requirements.txt"
if errorlevel 1 goto falha
echo Instalacao concluida. Abra Iniciar.bat.
echo VLC 64 bits e Microsoft Edge WebView2 Runtime precisam estar instalados.
if /i not "%~1"=="--sem-pausa" pause
exit /b 0
:falha
echo A instalacao nao foi concluida. Confira sua conexao e o Python 64 bits.
if /i not "%~1"=="--sem-pausa" pause
exit /b 1
