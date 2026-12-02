$root = Split-Path $PSScriptRoot -Parent
$pidFile = Join-Path $PSScriptRoot ".server.pid"

if ((Test-Path $pidFile) -and (Get-Process -Id (Get-Content $pidFile) -ErrorAction SilentlyContinue)) {
    Write-Host "Already running. Stop it first with scripts/stop.ps1"
    exit 1
}

uv sync --project "$root/backend"
$python = Join-Path $root "backend/.venv/Scripts/python.exe"
$log = Join-Path $PSScriptRoot "server.log"
$port = if ($env:PORT) { $env:PORT } else { "8000" }

$proc = Start-Process $python `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", $port `
    -WorkingDirectory (Join-Path $root "backend") `
    -RedirectStandardOutput $log -RedirectStandardError "$log.err" `
    -WindowStyle Hidden -PassThru
for ($i = 0; $i -lt 30; $i++) {
    if ($proc.HasExited) { break }
    try {
        Invoke-WebRequest "http://127.0.0.1:$port/api/hello" -UseBasicParsing | Out-Null
        $ready = $true
        break
    } catch { Start-Sleep -Milliseconds 500 }
}
if (-not $ready) {
    if (-not $proc.HasExited) { Stop-Process -Id $proc.Id }
    Write-Host "Server failed to start. See scripts/server.log.err"
    exit 1
}
$proc.Id | Set-Content $pidFile
Write-Host "Server started on http://localhost:$port (PID $($proc.Id))"
