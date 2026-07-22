$ErrorActionPreference = "Continue"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$ensureScript = Join-Path $projectRoot "ensure_server.ps1"
$logPath = Join-Path $projectRoot "server_watchdog.log"

function Write-WatchdogLog($message) {
    $line = "{0} {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $message
    Add-Content -LiteralPath $logPath -Value $line -Encoding UTF8
}

Write-WatchdogLog "watchdog_loop_started pid=$PID"

while ($true) {
    try {
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $ensureScript | Out-Null
    }
    catch {
        Write-WatchdogLog "watchdog_loop_error $($_.Exception.Message)"
    }
    Start-Sleep -Seconds 60
}
