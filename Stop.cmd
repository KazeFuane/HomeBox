@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "DOCKER_HOST="
set "DOCKER_CONTEXT="
set "PATH=%LOCALAPPDATA%\Programs\DockerDesktop\resources\bin;%ProgramFiles%\Docker\Docker\resources\bin;%PATH%"
set "HB_ENGINE="
call Engine.cmd
if not defined HB_ENGINE (
  echo The requested action could not be verified. Check Docker Desktop.
  if /I "%~1" NEQ "quiet" pause
  exit /b 1
)
if exist compose.funnel.yaml call Remote-Off.cmd quiet
if exist tunnel.token (
  docker.exe --context %HB_ENGINE% compose -f compose.yaml -f compose.remote.yaml stop tunnel remote
  if errorlevel 1 echo Check remote services in Docker Desktop.
)
docker.exe --context %HB_ENGINE% compose -f compose.yaml stop
pause
