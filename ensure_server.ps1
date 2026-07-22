$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$pythonPath = "C:\Users\hzlichangxin\AppData\Local\Programs\Python\Python312\python.exe"
$healthUrl = "http://10.107.9.118:8080/api/health"
$logPath = Join-Path $projectRoot "server_watchdog.log"

function Write-WatchdogLog($message) {
    $line = "{0} {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $message
    Add-Content -LiteralPath $logPath -Value $line -Encoding UTF8
}

function Test-ServerHealthy {
    try {
        $health = Invoke-RestMethod -Uri $healthUrl -TimeoutSec 5
        return ($health.status -eq "ok" -and $health.project_root -eq $projectRoot)
    }
    catch {
        return $false
    }
}

Set-Location $projectRoot

if (-not (Test-Path -LiteralPath $pythonPath)) {
    Write-WatchdogLog "python_missing path=$pythonPath"
    exit 1
}

if (Test-ServerHealthy) {
    exit 0
}

$listeners = @(Get-NetTCPConnection -LocalPort 8080 -State Listen -ErrorAction SilentlyContinue)
foreach ($listener in $listeners) {
    $proc = Get-Process -Id $listener.OwningProcess -ErrorAction SilentlyContinue
    if ($proc -and $proc.ProcessName -eq "python") {
        Write-WatchdogLog "stopping_unhealthy_python pid=$($proc.Id)"
        Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
    }
    elseif ($proc) {
        Write-WatchdogLog "port_occupied_by_non_python pid=$($proc.Id) name=$($proc.ProcessName)"
        exit 2
    }
}

Start-Process -FilePath $pythonPath -ArgumentList "main.py" -WorkingDirectory $projectRoot -WindowStyle Hidden
Start-Sleep -Seconds 5

if (Test-ServerHealthy) {
    Write-WatchdogLog "server_started url=$healthUrl"
    exit 0
}

Write-WatchdogLog "server_start_failed url=$healthUrl"
exit 3
