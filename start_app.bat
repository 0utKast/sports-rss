@echo off
setlocal ENABLEDELAYEDEXPANSION

set "HOST=127.0.0.1"
set "PORT=8000"
set "TITLE=SportsRSS"

REM Ir a la carpeta del script
cd /d "%~dp0"

REM Crear entorno virtual si no existe
if not exist ".venv\Scripts\python.exe" (
  echo [Setup] Creando entorno virtual .venv ...
  py -3 -m venv .venv 2>nul || python -m venv .venv
)

REM Instalar dependencias
echo [Setup] Instalando dependencias...
".venv\Scripts\python.exe" -m pip install --upgrade pip >nul 2>&1
".venv\Scripts\python.exe" -m pip install -r requirements.txt

REM Buscar un puerto libre empezando en %PORT%
setlocal DisableDelayedExpansion
set "_try=0"
set "_max=20"
:find_port
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":%PORT%"') do (
  set /a PORT+=1
  set /a _try+=1
  if %_try% LSS %_max% goto find_port
)
endlocal & set "PORT=%PORT%"

echo %PORT%> .server_port
echo [Start] Iniciando servidor en http://%HOST%:%PORT% ...

REM Abrir el servidor en una nueva ventana con titulo identificable y logs visibles
start "%TITLE%" cmd /k ".venv\Scripts\python.exe" -m uvicorn app.main:app --host %HOST% --port %PORT%

REM Abrir el navegador (pequeño retraso)
timeout /t 1 /nobreak >nul 2>&1
start "" http://%HOST%:%PORT%/

echo [OK] Servidor lanzado. Ventana: %TITLE%
exit /b 0
