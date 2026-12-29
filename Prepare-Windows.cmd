@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "ps=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
set "next=Start.cmd"
if /I "%~1"=="remote" set "next=Remote.cmd"
if /I "%~2"=="repair" goto platform
echo Checking Windows Virtual Machine Platform...
"%ps%" -NoProfile -NonInteractive -Command "try { $f=Get-CimInstance -ClassName Win32_OptionalFeature -ErrorAction Stop | Where-Object { $_.Name -eq 'VirtualMachinePlatform' }; if ($f.InstallState -eq 1) {exit 0}; if ($f.InstallState -in 2,3) {exit 10}; exit 20 } catch {exit 20}"
set "state=%errorlevel%"
if "%state%"=="10" goto platform
if "%state%"=="0" goto wslcheck
echo Windows could not report the feature state. Checking WSL before trying Docker.
goto wslcheck

:platform
echo Docker needs Windows Virtual Machine Platform. This is the prerequisite from the installer log.
echo The next step asks Windows to enable it with DISM. Administrator approval is required.
echo HomeBox will not restart the PC. Save your work and restart when prompted.
choice.exe /C YN /M "Enable Virtual Machine Platform on this PC"
if not "%errorlevel%"=="1" goto declined
"%ps%" -NoProfile -NonInteractive -Command "try { $dir=[Environment]::SystemDirectory; $p=Start-Process -FilePath (Join-Path $dir 'dism.exe') -WorkingDirectory $dir -ArgumentList '/Online /Enable-Feature /FeatureName:VirtualMachinePlatform /All /NoRestart' -Verb RunAs -PassThru -Wait -ErrorAction Stop; exit $p.ExitCode } catch { Write-Host $_.Exception.Message; exit 1 }"
set "rc=%errorlevel%"
if "%rc%"=="0" goto restart
if "%rc%"=="3010" goto restart
echo Windows could not enable Virtual Machine Platform. DISM returned %rc%.
echo An administrator can run this in PowerShell:
echo dism.exe /online /enable-feature /featurename:VirtualMachinePlatform /all /norestart
goto fail

:wslcheck
echo Checking the Windows Subsystem for Linux version...
"%ps%" -NoProfile -NonInteractive -Command "$exe=Join-Path ([Environment]::SystemDirectory) 'wsl.exe'; if (-not (Test-Path -LiteralPath $exe)) {exit 21}; $out=(& $exe --version 2>$null | Out-String).Replace([string][char]0,''); if ($LASTEXITCODE -ne 0) {exit 11}; if ($out -match '[0-9]+\.[0-9]+\.[0-9]+') { if ([version]$Matches[0] -lt [version]'2.1.5') {exit 12}; exit 0 }; exit 20"
set "state=%errorlevel%"
if "%state%"=="0" exit /b 0
if "%state%"=="11" goto installwsl
if "%state%"=="12" goto updatewsl
if "%state%"=="21" goto missing
echo Could not read the WSL version. Docker will check its requirements.
exit /b 0

:installwsl
echo A current WSL installation could not be confirmed.
echo You can install WSL without adding an Ubuntu distribution.
choice.exe /C YN /M "Run wsl --install --no-distribution with Windows administrator approval"
if not "%errorlevel%"=="1" goto declined
"%ps%" -NoProfile -NonInteractive -Command "try { $dir=[Environment]::SystemDirectory; $p=Start-Process -FilePath (Join-Path $dir 'wsl.exe') -WorkingDirectory $dir -ArgumentList '--install --no-distribution' -Verb RunAs -PassThru -Wait -ErrorAction Stop; exit $p.ExitCode } catch { Write-Host $_.Exception.Message; exit 1 }"
set "rc=%errorlevel%"
if "%rc%"=="0" goto restart
if "%rc%"=="3010" goto restart
echo WSL installation returned %rc%. Check wsl --status and wsl --update in an administrator terminal.
goto fail

:updatewsl
echo Docker requires WSL version 2.1.5 or later.
choice.exe /C YN /M "Run wsl --update"
if not "%errorlevel%"=="1" goto declined
"%SystemRoot%\System32\wsl.exe" --update
set "rc=%errorlevel%"
if "%rc%"=="0" exit /b 0
if "%rc%"=="3010" goto restart
echo WSL update returned %rc%. Review the Windows message above.
goto fail

:restart
echo.
echo Windows completed the prerequisite step. Save your work and choose Restart in Windows.
echo After the restart, open %next% again in this folder.
echo Docker and HomeBox setup will continue then.
goto fail
:missing
echo Windows could not find wsl.exe. See https://learn.microsoft.com/windows/wsl/install
goto fail
:declined
echo Windows setup was declined. HomeBox did not start.
:fail
pause
exit /b 1
