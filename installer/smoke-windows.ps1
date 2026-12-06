
param([ValidatePattern('^\d+\.\d+\.\d+$')][string]$Version = '1.0.0')
$ErrorActionPreference = 'Stop'
$root = Join-Path (Split-Path -Parent $PSScriptRoot) 'build'
$trial = Join-Path $root ('smoke-' + [guid]::NewGuid())
$program = Join-Path $trial 'program'
$appData = Join-Path $trial 'appdata'
$localData = Join-Path $trial 'local'
$artifact = Join-Path (Split-Path -Parent $PSScriptRoot) "dist\release\TWENTY-Vice-Setup-$Version.exe"
if (-not (Test-Path -LiteralPath $artifact -PathType Leaf)) { throw 'Windows installer not found.' }
$product = '{0A76F547-A754-4D44-AF06-BF5D2141642A}_is1'
if (Test-Path "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\$product") {
    throw 'Run the installer smoke test using a Windows account without an existing TWENTY installation.'
}
$previousAppData = $env:APPDATA
$previousLocalData = $env:LOCALAPPDATA
$previousTemp = $env:TEMP
$previousTmp = $env:TMP
$env:APPDATA = $appData
$env:LOCALAPPDATA = $localData
$env:TEMP = Join-Path $trial 'temp'
$env:TMP = $env:TEMP
$listener = $null
try {
    New-Item -ItemType Directory -Path $appData,$localData,$env:TEMP -Force | Out-Null
    $install = Start-Process -WindowStyle Hidden -FilePath $artifact -ArgumentList (
        '/VERYSILENT /SUPPRESSMSGBOXES /SP- /NORESTART /DIR="' + $program + '" /LOG="' + (Join-Path $trial 'setup.log') + '"'
    ) -PassThru
    if (-not $install.WaitForExit(90000)) {
        Stop-Process -Id $install.Id
        throw 'Windows installer timed out. See the smoke test setup.log.'
    }
    if ($install.ExitCode -ne 0) { throw 'Windows installer smoke install failed.' }
    $pythonless = Join-Path $program 'TWENTY-Vice.exe'
    $listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, 8401)
    try { $listener.Start() } catch { $listener = $null }
    $binary = Start-Process -WindowStyle Hidden -FilePath $pythonless -ArgumentList '--smoke-test' -PassThru
    if (-not $binary.WaitForExit(90000)) {
        Stop-Process -Id $binary.Id
        throw 'Installed binary did not finish its smoke test.'
    }
    if ($binary.ExitCode -ne 0) { throw 'Installed binary smoke test failed.' }
    $remove = Start-Process -WindowStyle Hidden -FilePath (Join-Path $program 'unins000.exe') -ArgumentList (
        '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART'
    ) -Wait -PassThru
    if ($remove.ExitCode -ne 0) { throw 'Windows installer smoke uninstall failed.' }
    if (-not (Test-Path (Join-Path $localData 'TWENTY-Vice\data\twenty_questions.sqlite3'))) {
        throw 'Silent uninstall did not keep the player database.'
    }
    Write-Output 'Install, no-key setup, offline practice win and loss, saved-game restart, and uninstall retention passed.'
} finally {
    if ($listener) { $listener.Stop() }
    $env:APPDATA = $previousAppData
    $env:LOCALAPPDATA = $previousLocalData
    $env:TEMP = $previousTemp
    $env:TMP = $previousTmp
}
