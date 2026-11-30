@echo off
rem Abre el editor de mods desde el codigo fuente.
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe call entorno.bat instalar
.venv\Scripts\python.exe editor_mods.py %*
