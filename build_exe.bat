@echo off
setlocal

cd /d "%~dp0"

echo.
echo ==========================================
echo   BUILD PRO DE PROCESADORFACTURAS (.exe)
echo ==========================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] No se encontro el entorno virtual .venv
    echo.
    echo Crea el entorno con:
    echo   py -m venv .venv
    echo.
    echo Luego activalo e instala dependencias:
    echo   .venv\Scripts\activate
    echo   pip install -r requirements-dev.txt
    echo.
    pause
    exit /b 1
)

call ".venv\Scripts\activate"

where pyinstaller >nul 2>&1
if errorlevel 1 (
    echo [ERROR] PyInstaller no esta disponible en este entorno.
    echo Ejecuta:
    echo   pip install -r requirements-dev.txt
    echo.
    pause
    exit /b 1
)

set "WORK_DIR=%LOCALAPPDATA%\ProcesadorFacturas_build"
set "DIST_ROOT=%LOCALAPPDATA%\ProcesadorFacturas_dist"
set "DIST_DIR=%DIST_ROOT%\ProcesadorFacturas"

echo [INFO] Workpath: %WORK_DIR%
echo [INFO] Distpath : %DIST_ROOT%
echo.

pyinstaller ^
  --noconfirm ^
  --clean ^
  --onedir ^
  --windowed ^
  --noupx ^
  --name ProcesadorFacturas ^
  --icon "assets\app.ico" ^
  --version-file "version_info.txt" ^
  --workpath "%WORK_DIR%" ^
  --distpath "%DIST_ROOT%" ^
  main.py

if errorlevel 1 (
    echo.
    echo [ERROR] El build con PyInstaller fallo.
    echo Revisa los mensajes anteriores.
    echo.
    pause
    exit /b 1
)

echo [INFO] Preparando carpetas externas...

if not exist "%DIST_DIR%\config" mkdir "%DIST_DIR%\config"
if not exist "%DIST_DIR%\data" mkdir "%DIST_DIR%\data"
if not exist "%DIST_DIR%\logs" mkdir "%DIST_DIR%\logs"

if exist "config\config.template.json" (
    copy /Y "config\config.template.json" "%DIST_DIR%\config\config.template.json" >nul
)

if exist "config\config.local.json" (
    copy /Y "config\config.local.json" "%DIST_DIR%\config\config.local.json" >nul
)

if exist "README.txt" (
    copy /Y "README.txt" "%DIST_DIR%\README.txt" >nul
)

echo.
echo ==========================================
echo   BUILD COMPLETADO CORRECTAMENTE
echo ==========================================
echo.
echo Carpeta lista para probar/distribuir:
echo   %DIST_DIR%
echo.
echo IMPORTANTE:
echo - Distribuye TODA la carpeta "%DIST_DIR%"
echo - No distribuyas solo el .exe
echo - Verifica que dentro existan:
echo     config\
echo     data\
echo     logs\
echo.
pause
endlocal
