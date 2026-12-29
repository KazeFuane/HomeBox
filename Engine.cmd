@echo off
rem Called from a launcher that already uses SETLOCAL. Export the selected local context.
set "HB_ENGINE="
set "DOCKER_CONTEXT="
set "DOCKER_HOST="
set "DOCKER_CERT_PATH="
set "DOCKER_TLS_VERIFY="
set "HB_VERBOSE=%~1"
set "HB_CLI=%LOCALAPPDATA%\Programs\DockerDesktop\resources\bin\docker.exe"
if not exist "%HB_CLI%" set "HB_CLI=%ProgramFiles%\Docker\Docker\resources\bin\docker.exe"
if not exist "%HB_CLI%" goto missing
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop'; function Probe([string]$arguments) { $s=New-Object Diagnostics.ProcessStartInfo; $s.FileName=$env:HB_CLI; $s.Arguments=$arguments; $s.UseShellExecute=$false; $s.RedirectStandardOutput=$true; $s.RedirectStandardError=$true; $s.CreateNoWindow=$true; $p=[Diagnostics.Process]::Start($s); try { $out=$p.StandardOutput.ReadToEndAsync(); $err=$p.StandardError.ReadToEndAsync(); if(-not $p.WaitForExit(5000)){ $p.Kill(); throw 'Docker CLI timed out after 5 seconds' }; if($p.ExitCode -ne 0){ throw $err.Result.Trim() }; return $out.Result.Trim() } finally { $p.Dispose() } }; foreach($ctx in @('desktop-linux','default')) { try { $endpoint=Probe ('context inspect '+$ctx+' --format {{.Endpoints.docker.Host}}'); if(-not $endpoint.StartsWith('npipe:////./pipe/')){throw 'Skipping a non-local Docker endpoint'}; $kind=Probe ('--context '+$ctx+' info --format {{.OSType}}'); if($kind -ne 'linux'){throw ('Expected Linux containers, received '+$kind)}; if($ctx -eq 'desktop-linux'){exit 10}; exit 11 } catch { if($env:HB_VERBOSE -ne 'quiet'){Write-Host ($ctx+' - '+$_.Exception.Message)} } }; exit 1"
set "HB_RESULT=%errorlevel%"
if "%HB_RESULT%"=="10" set "HB_ENGINE=desktop-linux"
if "%HB_RESULT%"=="11" set "HB_ENGINE=default"
if not defined HB_ENGINE goto failed
echo Connected to local Docker Linux engine through %HB_ENGINE%.
exit /b 0
:missing
echo Docker Desktop CLI was not found in either standard install folder.
exit /b 1
:failed
if /I "%~1"=="quiet" exit /b 1
echo HomeBox could not reach a local Linux engine. Check the messages above.
exit /b 1
