@echo off
set SCRIPT_NAME=%1
if "%SCRIPT_NAME%"=="" (
    echo Usage: run_job.bat script_name
    exit /b 1
)

cd /d "d:\资料-重整\学习资料\重整再生器\tmp"

echo [1/3] Ensuring COMSOL Server is active...
powershell -NoProfile -ExecutionPolicy Bypass -Command "& { if (-not (Get-NetTCPConnection -LocalPort 2036 -ErrorAction SilentlyContinue)) { Start-Process 'D:\COMSOL60\Multiphysics\bin\win64\comsolmphserver.exe' -ArgumentList '-port 2036 -silent' -WindowStyle Hidden; Start-Sleep -Seconds 5 } }"

echo [2/3] Checking Port 2036 status...
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-NetTCPConnection -LocalPort 2036 | Select-Object LocalPort, State"

echo [3/3] Running MATLAB: %SCRIPT_NAME%
D:\MATLAB\R2022b\bin\matlab.exe -batch "run('d:\资料-重整\学习资料\重整再生器\tmp\%SCRIPT_NAME%.m');"
