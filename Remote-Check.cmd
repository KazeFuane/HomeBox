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
%dc% ps
%dc% exec -T link tailscale --socket=/tmp/homebox.sock funnel status || goto stopped
%dc% exec -T away python pairing.py ready || goto stopped
%dc% exec -T away python pairing.py check
if errorlevel 3 goto stopped
if errorlevel 2 goto pending
if errorlevel 1 goto stopped
echo Open that address in your second laptop's browser.
pause
exit /b 0
:pending
echo If this persists, review the DNS and Funnel section of REMOTE.md.
pause
exit /b 2
:stopped
echo Verification failed. Do not enter credentials. See REMOTE.md or run Remote-Off.cmd.
pause
exit /b 1
