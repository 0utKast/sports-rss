@echo off
setlocal ENABLEDELAYEDEXPANSION

set "PORT=8000"
set "TITLE=SportsRSS"

REM Leer puerto usado si existe
if exist ".server_port" (
  for /f "usebackq delims=" %%p in (".server_port") do set "PORT=%%p"
)

REM 1) Intentar cerrar por título de ventana (la que abre start_app.bat)
for /f "tokens=*" %%P in ('tasklist /v ^| findstr /I /C:"%TITLE%"') do (
  echo [Stop] Cerrando ventana "%TITLE%" y procesos asociados...
  taskkill /F /T /FI "WINDOWTITLE eq %TITLE%" >nul 2>&1
  goto :CHECK_PORT
)

:CHECK_PORT
REM 2) Si sigue algo escuchando en el puerto, matar por PID del puerto
set "KILLED="
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":%PORT%"') do (
  set "PID=%%a"
  if not "!PID!"=="" (
    if not defined LASTPID if not "!PID!"=="0" (
      echo [Stop] Terminando proceso PID !PID! en puerto %PORT% ...
      taskkill /F /PID !PID! >nul 2>&1
      set "KILLED=1"
      set "LASTPID=!PID!"
    )
  )
)

if defined KILLED (
  echo [OK] Aplicacion detenida.
) else (
  echo [Info] No se encontraron procesos para detener (puerto %PORT%).
)

REM Limpiar archivo de puerto si ya no hay nadie escuchando
set "ANY="
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":%PORT%"') do set "ANY=1"
if not defined ANY if exist ".server_port" del /f /q .server_port >nul 2>&1

exit /b 0
