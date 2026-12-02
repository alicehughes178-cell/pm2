$pidFile = Join-Path $PSScriptRoot ".server.pid"

if (-not (Test-Path $pidFile)) {
    Write-Host "Not running"
    exit 0
}

Stop-Process -Id (Get-Content $pidFile) -ErrorAction SilentlyContinue
Remove-Item $pidFile
Write-Host "Server stopped"
