param (
    [Parameter(Mandatory=$true)][string]$ScriptBaseName
)

$WorkDir = $PSScriptRoot
Set-Location $WorkDir

# 1. Port 2036 check & auto-recover
$port = Get-NetTCPConnection -LocalPort 2036 -ErrorAction SilentlyContinue
if (-not $port) {
    Write-Host "[SOP] Port 2036 not active. Starting COMSOL Server..."
    Start-Process -FilePath "D:\COMSOL60\Multiphysics\bin\win64\comsolmphserver.exe" -ArgumentList "-port 2036 -silent" -WindowStyle Hidden
    for ($i = 0; $i -lt 15; $i++) {
        Start-Sleep -Seconds 1
        if (Get-NetTCPConnection -LocalPort 2036 -ErrorAction SilentlyContinue) {
            Write-Host "[SOP] COMSOL Server is listening on 2036."
            break
        }
    }
} else {
    Write-Host "[SOP] COMSOL Server is already running on 2036."
}

# 2. Run MATLAB batch job
$scriptPath = Join-Path $WorkDir "$ScriptBaseName.m"
Write-Host "[SOP] Executing MATLAB script: $scriptPath"
$matlab = "D:\MATLAB\R2022b\bin\matlab.exe"
& $matlab -batch "run('$scriptPath');"

Write-Host "[SOP] Job completed."