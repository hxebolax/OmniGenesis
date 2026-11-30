@echo off
rem Pasa las pruebas. Con "todo" incluye las lentas.
cd /d "%~dp0"
if "%1"=="todo" (.venv\Scripts\python.exe -m pytest pruebas -q) else (.venv\Scripts\python.exe -m pytest pruebas -q -m "not lenta")
pause
