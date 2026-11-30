@echo off
rem Compila el juego en dist\OmniGenesis.
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe call entorno.bat instalar
.venv\Scripts\python.exe herramientas\compilar.py %*
pause
