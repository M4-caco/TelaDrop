@echo off
setlocal
cd /d "%~dp0"
if not defined ANDROID_SDK_ROOT if defined ANDROID_HOME set "ANDROID_SDK_ROOT=%ANDROID_HOME%"
if not defined ANDROID_SDK_ROOT set "ANDROID_SDK_ROOT=%LOCALAPPDATA%\Android\Sdk"
if defined JAVA_HOME set "PATH=%JAVA_HOME%\bin;%PATH%"
where javac >nul 2>&1
if errorlevel 1 (
 echo JDK nao encontrado. Instale o JDK 17 ou configure JAVA_HOME.
 goto fail
)
if not exist "%ANDROID_SDK_ROOT%\platforms\android-35\android.jar" (
 echo Instale Android SDK Platform 35 pelo SDK Manager do Android Studio.
 goto fail
)
if not exist "%ANDROID_SDK_ROOT%\build-tools\35.0.0\aapt.exe" (
 echo Instale Android SDK Build-Tools 35.0.0 pelo SDK Manager.
 goto fail
)
if not exist runtime_assets mkdir runtime_assets
python android\build_apk.py --platform-jar "%ANDROID_SDK_ROOT%\platforms\android-35\android.jar" --build-tools-dir "%ANDROID_SDK_ROOT%\build-tools\35.0.0" --output runtime_assets\MultiClean-Android.apk
if errorlevel 1 goto fail
echo APK beta.31 compilado em runtime_assets\MultiClean-Android.apk.
echo Reinicie o MultiClean e instale por cima do APK anterior.
pause
exit /b 0
:fail
echo Nao foi possivel compilar. Confira os requisitos acima.
pause
exit /b 1
