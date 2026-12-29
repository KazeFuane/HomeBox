@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
title HomeBox - Remote access
echo HomeBox from another network
echo.
echo This makes the HomeBox sign-in page publicly reachable at a Tailscale HTTPS address.
echo The browser requires your password and a phone authenticator code.
echo A dedicated HomeBox node will join your Tailscale account.
echo Use only on personal or approved devices and networks.
echo To turn off this connection later, run Remote-Off.cmd.
echo.
choice /C YN /M "Set up or reconnect Tailscale Funnel for HomeBox"
if errorlevel 2 exit /b 0
if not errorlevel 1 exit /b 1
call Start.cmd remote
if errorlevel 1 exit /b 1
set "DOCKER_HOST="
set "DOCKER_CONTEXT="
set "DOCKER_TLS_VERIFY="
set "DOCKER_CERT_PATH="
set "HOMETAB_PASSWORD="
set "VIEWER_PASSWORD="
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
set "ts=exec -T link tailscale --socket=/tmp/homebox.sock"
echo.
echo [1/5] Starting the HomeBox connector on this PC...
%dc% config --quiet || goto failed
%dc% stop away || goto failed
%dc% build away || goto failed
%dc% up -d --no-deps link || goto failed
set /a waitcount=0 >nul
:socket
%dc% exec -T link sh -c "test -S /tmp/homebox.sock" >nul 2>&1
if not errorlevel 1 goto account
timeout.exe /t 2 /nobreak >nul
set /a waitcount+=1 >nul
if %waitcount% LSS 25 goto socket
echo The connector did not start.
goto failed

:account
echo [2/5] If a Tailscale link appears, open it on this PC and sign in.
%dc% %ts% up --hostname=homebox --accept-dns=false --timeout=5m || goto failed
%dc% %ts% status --json | %dc% run --rm --no-deps -T enrollment python pairing.py host
if errorlevel 1 goto failed
echo [3/5] Pair your phone. Do not share setup keys or codes.
%dc% run --rm --no-deps -T enrollment python pairing.py pair || goto failed
cls
echo [4/5] Checking the password and two-factor sign-in page...
%dc% up -d away || goto failed
%dc% exec -T away python pairing.py ready || goto failed
echo [5/5] If Tailscale prints an approval link, open it and review the Funnel settings.
%dc% %ts% funnel --bg --https=443 http://127.0.0.1:8080 || goto failed
echo Testing the assigned address over HTTPS...
%dc% exec -T away python pairing.py check
if errorlevel 3 goto failed
if errorlevel 2 goto pending
if errorlevel 1 goto failed
echo Use that HTTPS address from your other laptop.
goto finish

:pending
echo The address has not been confirmed yet. Wait ten minutes, then run Remote-Check.cmd.
echo Only sign in after confirming the address. Do not ignore certificate warnings.
:finish
echo HomeBox password - keep it private and save it in your password manager:
powershell.exe -NoProfile -NonInteractive -Command "(Select-String -LiteralPath '.env' -Pattern '^HOMETAB_PASSWORD=' | Select-Object -First 1).Line -replace '^HOMETAB_PASSWORD=',''"
echo Use a new six-digit code with this password. Close this window when done.
echo Run Remote-Off.cmd to disconnect the public address.
pause
exit /b 0
:failed
echo Remote setup did not complete. Stopping the remote services.
%dc% stop away link || echo Check Docker Desktop and stop the away and link services.
echo Your local profile is retained. See REMOTE.md.
pause
exit /b 1
