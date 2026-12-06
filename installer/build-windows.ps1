
param(
    [ValidatePattern('^\d+\.\d+\.\d+$')][string]$Version = '1.0.0',
    [string]$Compiler = $env:INNO_ISCC,
    [string]$Python = 'python',
    [switch]$UseGenerated
)
$ErrorActionPreference = 'Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    if (-not $Compiler) {
        $command = Get-Command ISCC.exe -ErrorAction SilentlyContinue
        $Compiler = if ($command) { $command.Source } else { Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Inno Setup 6\ISCC.exe' }
    }
    if (-not (Test-Path -LiteralPath $Compiler -PathType Leaf)) { throw 'Install Inno Setup 6 or pass -Compiler.' }
    if (-not $UseGenerated) {
        npm.cmd --prefix frontend run generate
        if ($LASTEXITCODE -ne 0) { throw 'Nuxt generation failed.' }
    }
    & $Python -m PyInstaller --noconfirm --clean installer/twenty.spec
    if ($LASTEXITCODE -ne 0) { throw 'Runtime bundling failed.' }
    & $Python installer/verify_release.py --bundle dist/TWENTY-Vice
    if ($LASTEXITCODE -ne 0) { throw 'Runtime verification failed.' }
    & $Compiler "/DVersion=$Version" installer/windows.iss
    if ($LASTEXITCODE -ne 0) { throw 'Windows installer compilation failed.' }
    & $Python installer/verify_release.py --hash "dist/release/TWENTY-Vice-Setup-$Version.exe"
    if ($LASTEXITCODE -ne 0) { throw 'Checksumming failed.' }
} finally {
    Pop-Location
}
