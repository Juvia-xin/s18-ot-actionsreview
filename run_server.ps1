$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$pythonPath = "C:\Users\hzlichangxin\AppData\Local\Programs\Python\Python312\python.exe"

Set-Location $projectRoot
if (-not (Test-Path -LiteralPath $pythonPath)) {
    throw "Python 未找到: $pythonPath"
}

& $pythonPath main.py
