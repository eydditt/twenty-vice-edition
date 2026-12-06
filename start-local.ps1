$ErrorActionPreference = 'Stop'
$project = $PSScriptRoot
$frontend = Join-Path $project 'frontend'

function Test-ListenPort([int]$port) {
    $client = [System.Net.Sockets.TcpClient]::new()
    try {
        return $client.ConnectAsync('127.0.0.1', $port).Wait(250) -and $client.Connected
    } catch {
        return $false
    } finally {
        $client.Dispose()
    }
}

if (-not (Test-Path -LiteralPath (Join-Path $frontend 'node_modules/.bin/nuxt.cmd'))) {
    throw 'Install the frontend dependencies first with npm.cmd --prefix frontend ci.'
}
foreach ($port in @(8401, 3000)) {
    if (Test-ListenPort $port) {
        throw "Port $port is already in use. Stop the matching local server or use the separate launch commands."
    }
}

$python = & conda run -n game python -c 'import sys; print(sys.executable)' |
    ForEach-Object { $_.Trim() } |
    Where-Object { $_ -and (Test-Path -LiteralPath $_ -PathType Leaf) } |
    Select-Object -Last 1
if ($LASTEXITCODE -ne 0 -or -not $python) {
    throw 'The Conda game interpreter could not be located.'
}
$backend = Start-Process -FilePath $python -ArgumentList @('-B','-m','backend.main') -WorkingDirectory $project -WindowStyle Hidden -PassThru
$exitCode = 1
try {
    $ready = $false
    for ($attempt = 0; $attempt -lt 24; $attempt++) {
        if ($backend.HasExited) { break }
        try {
            $health = Invoke-RestMethod 'http://127.0.0.1:8401/health/db' -TimeoutSec 1
            if ($health.status -eq 'ok') { $ready = $true; break }
        } catch {
            Start-Sleep -Milliseconds 350
        }
    }
    if (-not $ready) {
        throw 'FastAPI did not become ready. Check PostgreSQL setup or run python -m backend.main for diagnostics.'
    }
    Write-Host 'FastAPI is ready. Open http://127.0.0.1:3000 when Nuxt starts.'
    Push-Location -LiteralPath $frontend
    try {
        & npm.cmd run dev
        $exitCode = $LASTEXITCODE
    } finally {
        Pop-Location
    }
} finally {
    if (-not $backend.HasExited) { Stop-Process -InputObject $backend }
}
exit $exitCode
