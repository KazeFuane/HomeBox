@echo off
setlocal EnableExtensions DisableDelayedExpansion
title HomeBox - Local setup
cd /d "%~dp0" || goto missing
if not exist "gateway\server.py" goto missing
if not exist "compose.yaml" goto missing
echo HomeBox - Windows setup
echo.
echo [1/4] Checking Docker Desktop...
set "HOMETAB_PASSWORD="
set "VIEWER_PASSWORD="
set "DOCKER_HOST="
set "DOCKER_CONTEXT="
set "DOCKER_TLS_VERIFY="
set "DOCKER_CERT_PATH="
set "COMPOSE_FILE="
set "COMPOSE_PROJECT_NAME="
set "next=Start.cmd"
set "launchMode=local"
if /I "%~1"=="remote" set "next=Remote.cmd"
if /I "%~1"=="remote" set "launchMode=remote"
if not exist "Engine.cmd" goto missing
if not exist "Prepare-Windows.cmd" goto missing
call :locate
if defined desktop goto launch
call Prepare-Windows.cmd %launchMode%
if not "%errorlevel%"=="0" exit /b 1
where.exe winget.exe >nul 2>&1 || goto manual
echo Docker Desktop was not found in its usual locations.
echo Windows Package Manager can install it for your account.
choice /C YN /M "Install Docker Desktop for this PC now"
if errorlevel 2 goto declined
if not errorlevel 1 goto declined
winget.exe install --id Docker.DockerDesktop --exact --source winget --interactive --override "install --user"
set "installRC=%errorlevel%"
if not "%installRC%"=="0" goto installfailed
call :locate
if not defined desktop goto notfound

:launch
echo [2/4] Looking for the local Docker Linux engine...
echo Complete any Docker Desktop setup prompts. This can take a few minutes.
set "cli=%desktop%\resources\bin\docker.exe"
if not exist "%cli%" goto notfound
set "PATH=%desktop%\resources\bin;%PATH%"
call Engine.cmd quiet
if defined HB_ENGINE goto build
echo Starting Docker Desktop if necessary...
start "" "%desktop%\Docker Desktop.exe"
set /a tries=0 >nul
:waitengine
timeout.exe /t 3 /nobreak >nul
set /a tries+=1 >nul
echo Waiting for the Docker engine - check %tries% of 20...
call Engine.cmd quiet
if defined HB_ENGINE goto build
if %tries% LSS 20 goto waitengine
call Engine.cmd
if defined HB_ENGINE goto build
echo Keep Docker Desktop open. Run Check.cmd to repeat the connection test.
goto fail

:locate
set "desktop="
if exist "%ProgramFiles%\Docker\Docker\Docker Desktop.exe" set "desktop=%ProgramFiles%\Docker\Docker"
if exist "%LOCALAPPDATA%\Programs\DockerDesktop\Docker Desktop.exe" set "desktop=%LOCALAPPDATA%\Programs\DockerDesktop"
exit /b 0

:build
echo [3/4] Preparing your private browser. First launch downloads the images.
"%cli%" --context %HB_ENGINE% compose version || goto fail
if exist ".env" goto credentials
powershell.exe -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop'; $rng=[System.Security.Cryptography.RandomNumberGenerator]::Create(); function NewHomeBoxKey { $buffer=New-Object byte[] 20; $rng.GetBytes($buffer); [BitConverter]::ToString($buffer).Replace('-','').ToLowerInvariant() }; $values=@(('HOMETAB_PASSWORD='+(NewHomeBoxKey)),('VIEWER_PASSWORD='+(NewHomeBoxKey))); $file=[IO.File]::Open([IO.Path]::Combine((Get-Location).Path,'.env'),[IO.FileMode]::CreateNew); try { $data=[Text.Encoding]::ASCII.GetBytes(($values -join [Environment]::NewLine)+[Environment]::NewLine); $file.Write($data,0,$data.Length) } finally { $file.Dispose(); $rng.Dispose() }"
if errorlevel 1 goto fail
:credentials
findstr.exe /B /C:"VIEWER_PASSWORD=" .env >nul || goto old
findstr.exe /B /C:"HOMETAB_PASSWORD=" .env >nul || goto old
"%cli%" --context %HB_ENGINE% compose --env-file .env -f compose.yaml config --quiet || goto fail
"%cli%" --context %HB_ENGINE% compose --env-file .env -f compose.yaml up -d --build || goto fail
echo [4/4] Checking the gateway and the Chromium viewer...
"%cli%" --context %HB_ENGINE% compose --env-file .env -f compose.yaml exec -T gateway python check.py || goto check
powershell.exe -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop'; $client=New-Object Net.WebClient; $client.Proxy=$null; try { $page=$client.DownloadString('http://127.0.0.1:8787/'); if(-not $page.Contains('<title>HomeBox</title>')) { throw 'Unexpected local page' } } finally { $client.Dispose() }"
if errorlevel 1 goto check
echo.
if /I "%~1"=="remote" exit /b 0
echo Ready. Use the password below to sign in. Keep it private.
powershell.exe -NoProfile -NonInteractive -Command "(Select-String -LiteralPath '.env' -Pattern '^HOMETAB_PASSWORD=' | Select-Object -First 1).Line -replace '^HOMETAB_PASSWORD=',''"
echo.
echo Opening http://127.0.0.1:8787/
start "" "http://127.0.0.1:8787/"
echo Close this window after signing in.
pause
exit /b 0

:manual
echo Windows Package Manager was not found.
echo Install Docker Desktop from the official page, then run %next% again.
start "" "https://docs.docker.com/desktop/setup/install/windows-install/"
goto fail
:notfound
echo Docker Desktop setup returned but its program files were not found in the standard locations.
echo Complete any pending Docker installation or restart prompt, then run %next% again.
goto fail
:installfailed
echo Docker Desktop installation failed. Windows Package Manager returned %installRC%.
set "installLog=%LOCALAPPDATA%\Docker\install-log.txt"
if not exist "%installLog%" goto otherfailure
powershell.exe -NoProfile -NonInteractive -Command "$lines=Get-Content -LiteralPath $env:installLog -Tail 100 -ErrorAction SilentlyContinue; $last=$lines | Where-Object { $_ -match 'Prerequisite failed|Required Windows features are not enabled|InstallWorkflow.*\[E\]' } | Select-Object -Last 1; if ($last -match 'VirtualMachinePlatform|Virtual Machine Platform') {exit 10}; exit 0"
if "%errorlevel%"=="10" goto repair
:otherfailure
echo Review the installer message above. If Windows requests a restart, restart before running %next%.
echo Docker log location is "%installLog%".
goto fail
:repair
echo Docker reported a Virtual Machine Platform prerequisite failure.
call Prepare-Windows.cmd %launchMode% repair
exit /b 1
:missing
echo Extract the whole ZIP before running Start.cmd.
goto fail
:declined
echo No installation started.
goto fail
:old
echo This .env is incomplete or from HomeTab 0.1. Extract into a fresh private folder.
goto fail
:check
echo HomeBox could not verify the local viewer. Run Check.cmd to see the service status.
:fail
echo Setup stopped. Keep any passwords private.
pause
exit /b 1
