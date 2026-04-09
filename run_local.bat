@echo off
cd /d %~dp0

if exist .venv\Scripts\python.exe (
    .venv\Scripts\python.exe main.py
) else (
    echo No se encontro el entorno virtual .venv
    echo Crea el entorno con:
    echo    py -m venv .venv
    echo y luego instala dependencias con:
    echo    .venv\Scripts\activate
    echo    pip install -r requirements.txt
)

pause