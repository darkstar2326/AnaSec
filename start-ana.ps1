# start-ana.ps1 — brings up every service Ana depends on, in order, and
# waits for each to actually respond before starting the next one.
# Safe to re-run: skips anything that's already up instead of double-launching it.

$ErrorActionPreference = "Continue"
$AnaRoot = "C:\Users\DELL\Desktop\CODE\Ana"
$FreeLLMAPIRoot = "C:\Users\DELL\Desktop\CODE\freellmapi"
$LogDir = "$env:LOCALAPPDATA\Temp"

function Test-Port($port) {
    try {
        Invoke-WebRequest -Uri "http://localhost:$port/" -UseBasicParsing -TimeoutSec 2 -ErrorAction Stop | Out-Null
        return $true
    } catch {
        # A 4xx/5xx HTTP response still means something is listening;
        # only a connection-level failure means the port's actually down.
        return $_.Exception.Response -ne $null
    }
}

function Wait-Port($port, $label, $timeoutSec = 90) {
    Write-Host "  waiting for $label on port $port..." -NoNewline
    $elapsed = 0
    while (-not (Test-Port $port)) {
        if ($elapsed -ge $timeoutSec) {
            Write-Host " TIMED OUT after ${timeoutSec}s" -ForegroundColor Red
            return $false
        }
        Start-Sleep -Seconds 2
        $elapsed += 2
    }
    Write-Host " up." -ForegroundColor Green
    return $true
}

Write-Host "=== 1/5: Docker Desktop ===" -ForegroundColor Cyan
docker info *>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "  starting Docker Desktop..."
    Start-Process "C:\Program Files\Docker\Docker\Docker Desktop.exe"
    $elapsed = 0
    while ($true) {
        docker info *>$null
        if ($LASTEXITCODE -eq 0) { break }
        if ($elapsed -ge 120) { Write-Host "  Docker did not come up within 120s" -ForegroundColor Red; break }
        Start-Sleep -Seconds 3
        $elapsed += 3
    }
    Write-Host "  Docker ready." -ForegroundColor Green
} else {
    Write-Host "  already running." -ForegroundColor Green
}

Write-Host "=== 2/5: OmniRoute (port 20128) ===" -ForegroundColor Cyan
if (-not (Test-Port 20128)) {
    Start-Process -FilePath "omniroute" `
        -RedirectStandardOutput "$LogDir\omniroute.log" `
        -RedirectStandardError "$LogDir\omniroute.err.log" `
        -WindowStyle Hidden
    Wait-Port 20128 "OmniRoute" | Out-Null
} else {
    Write-Host "  already running." -ForegroundColor Green
}

Write-Host "=== 3/5: FreeLLMAPI (port 3001, Docker) ===" -ForegroundColor Cyan
if (-not (Test-Port 3001)) {
    Push-Location $FreeLLMAPIRoot
    docker compose up -d
    Pop-Location
    Wait-Port 3001 "FreeLLMAPI" | Out-Null
} else {
    Write-Host "  already running." -ForegroundColor Green
}

Write-Host "=== 4/5: Ana backend (port 8000) ===" -ForegroundColor Cyan
if (-not (Test-Port 8000)) {
    Push-Location "$AnaRoot\backend"
    Start-Process -FilePath ".\.venv\Scripts\python.exe" `
        -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000" `
        -RedirectStandardOutput "$LogDir\ana_backend.log" `
        -RedirectStandardError "$LogDir\ana_backend.err.log" `
        -WindowStyle Hidden
    Pop-Location
    Wait-Port 8000 "Ana backend" | Out-Null
} else {
    Write-Host "  already running." -ForegroundColor Green
}

Write-Host "=== 5/5: Ana frontend (port 3000) ===" -ForegroundColor Cyan
if (-not (Test-Port 3000)) {
    Push-Location "$AnaRoot\frontend"
    Start-Process -FilePath "npm.cmd" -ArgumentList "run", "dev" `
        -RedirectStandardOutput "$LogDir\ana_frontend.log" `
        -RedirectStandardError "$LogDir\ana_frontend.err.log" `
        -WindowStyle Hidden
    Pop-Location
    Wait-Port 3000 "Ana frontend" | Out-Null
} else {
    Write-Host "  already running." -ForegroundColor Green
}

Write-Host ""
Write-Host "Ana is ready: http://localhost:3000" -ForegroundColor Cyan
Start-Process "http://localhost:3000"
