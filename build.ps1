# Compila DuckTape y genera dist\DuckTape-<versión>-Setup.exe
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$version = (Select-String -Path "ducktape\config.py" -Pattern 'VERSION = "([\d.]+)"').Matches[0].Groups[1].Value
Write-Host "Compilando DuckTape $version"

python -m PyInstaller --noconfirm --clean DuckTape.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller ha fallado" }

$iscc = @(
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { throw "No encuentro Inno Setup 6 (winget install JRSoftware.InnoSetup)" }

& $iscc /Qp "/DAppVersion=$version" "installer\DuckTape.iss"
if ($LASTEXITCODE -ne 0) { throw "Inno Setup ha fallado" }

Write-Host "Listo: dist\DuckTape-$version-Setup.exe"
