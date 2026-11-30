@echo off
rem Abre el juego desde el codigo fuente.
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe call entorno.bat instalar
.venv\Scripts\python.exe main.py %*
