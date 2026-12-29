@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
set "DOCKER_HOST="
set "DOCKER_CONTEXT="
set "COMPOSE_PROJECT_NAME="
set "PATH=%LOCALAPPDATA%\Programs\DockerDesktop\resources\bin;%ProgramFiles%\Docker\Docker\resources\bin;%PATH%"
set "HB_ENGINE="
call Engine.cmd
if not defined HB_ENGINE (
  echo The requested action could not be verified. Check Docker Desktop.
  if /I "%~1" NEQ "quiet" pause
  exit /b 1
)
set "dc=docker.exe --context %HB_ENGINE% compose --env-file .env -f compose.yaml -f compose.funnel.yaml"
%dc% stop away
%dc% exec -T link tailscale --socket=/tmp/homebox.sock funnel reset
%dc% stop away link || goto failed
echo The HomeBox Funnel services are stopped. Your local browser stays running.
if /I "%~1"=="quiet" exit /b 0
pause
exit /b 0
:failed
echo Could not verify shutdown. Stop away and link in Docker Desktop.
if /I "%~1"=="quiet" exit /b 1
pause
exit /b 1
