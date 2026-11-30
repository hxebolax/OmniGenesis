@echo off
rem Crea el entorno virtual con Python 3.15 e instala las dependencias.
rem Uso: entorno.bat [instalar]
cd /d "%~dp0"
set PY=py -3.15
%PY% --version >/dev/null 2>&1
if errorlevel 1 set PY=python
if not exist .venv\Scripts\python.exe (
	echo Creando el entorno virtual...
	%PY% -m venv .venv
)
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-dev.txt
echo Entorno listo. Usa jugar.bat, editor.bat, probar.bat o compilar.bat.
if not "%1"=="instalar" pause
