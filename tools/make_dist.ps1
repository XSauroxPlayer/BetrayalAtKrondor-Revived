# Builds the playable release: the game from the GOG installer, our patched SX.OVL, DOSBox Staging, the soundfont,
# the launcher, settings and readme.
# Usage: powershell -ExecutionPolicy Bypass -File tools/make_dist.ps1 [-Installer path\to\setup_betrayal_at_krondor_*.exe]
# Writes dist\Betrayal at Krondor\ and dist\BetrayalAtKrondor-Revived.zip. Needs Python 3, 7-Zip and Visual Studio
# 2022 (C++).
param([string]$Installer = "")
$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$dist = Join-Path $root "dist"
$game = Join-Path $dist "Betrayal at Krondor"
$zip = Join-Path $dist "BetrayalAtKrondor-Revived.zip"
$sevenZip = "$env:ProgramFiles\7-Zip\7z.exe"
if (-not (Test-Path $sevenZip)) { throw "7-Zip not found: $sevenZip" }

python (Join-Path $root "tools\get_deps.py")
if ($LASTEXITCODE) { throw "tools\get_deps.py failed" }
# build.bat takes the launcher icon from the unpacked installer: unpack it first
$buildArgs = @("--out", $game)
if ($Installer) { $buildArgs += "--installer", $Installer }
Remove-Item $dist -Recurse -Force -ErrorAction SilentlyContinue
python (Join-Path $root "tools\build.py") @buildArgs
if ($LASTEXITCODE) { throw "tools\build.py failed" }
& (Join-Path $root "build.bat")
if ($LASTEXITCODE) { throw "build failed" }
Copy-Item (Join-Path $root "launcher\build\Release\Krondor.exe") $game

& $sevenZip a -tzip -mx=7 $zip $game | Out-Null
if ($LASTEXITCODE) { throw "zip failed" }
Write-Output "$zip ($([math]::Round((Get-Item $zip).Length / 1MB)) MB)"
