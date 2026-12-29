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
if not exist .env (
  echo HomeBox setup has not completed yet. Run Remote.cmd.
  pause
  exit /b 0
)
docker.exe --context %HB_ENGINE% compose -f compose.yaml ps
docker.exe --context %HB_ENGINE% compose -f compose.yaml exec -T gateway python check.py
pause
