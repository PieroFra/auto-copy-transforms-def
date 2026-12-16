# run_gates.ps1 — I 4 Gate comuni su ACTD (ASCII only, niente caratteri speciali)
param(
    [string]$Blender = ''
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$py = $null

# Autodiscovery Blender via find_blender.ps1
. (Join-Path $PSScriptRoot 'find_blender.ps1')
$install = Get-BlenderInstall $Blender
if (-not $install -or [string]::IsNullOrWhiteSpace($install.BlenderExe)) {
    throw 'BLENDER_NOT_FOUND | Blender non trovato dopo autodiscovery'
}
$blender = $install.BlenderExe
$py = $install.BlenderPython
if (-not $py -or -not (Test-Path $py)) { throw "Python di Blender non trovato: $py" }

Write-Host "Gate run: blender=$blender"
Write-Host "Gate run: python=$py"

# Gate 1 — Compilazione Python (py_compile su pacchetto + moduli + nuovi script)
Write-Host '=== GATE 1: py_compile ==='
$pyFiles = Get-ChildItem -Path (Join-Path $root 'actd_build\auto_copy_transforms_def\*.py') -ErrorAction SilentlyContinue
if (-not $pyFiles) { throw 'GATE1_FAIL | nessun file py nel pacchetto generato' }
& $py -m py_compile $pyFiles.FullName
if ($LASTEXITCODE -ne 0) { throw "GATE1_FAIL | py_compile exit=$LASTEXITCODE" }
Write-Host "GATE1_OK | py_compile files=$($pyFiles.Count)"

# Gate 1b — check versioni bloccante
Write-Host '=== GATE 1b: check_versions ==='
$versionOut = & $py (Join-Path $PSScriptRoot 'check_versions.py') 2>&1
$versionOut | ForEach-Object { Write-Host $_ }
if ($LASTEXITCODE -ne 0) { throw "GATE_VERSION_FAIL | exit=$LASTEXITCODE" }

# Gate 1c — hardcoded paths bloccante
Write-Host '=== GATE 1c: hardcoded_paths ==='
$hardOut = & $py (Join-Path $PSScriptRoot 'hardcoded_paths.py') --root $root 2>&1
$hardOut | ForEach-Object { Write-Host $_ }
if ($LASTEXITCODE -ne 0) { throw "GATE_HARDCODED_FAIL | exit=$LASTEXITCODE" }

# Gate 2 — Suite test Blender (runner esistente, via gate.ps1 con tag)
# MaxDiffLines 2000: le fasi multi-modulo (1.7.0: profili alias + compensazione
# assi rest) hanno diff legittimi sopra la soglia storica di 600 righe.
Write-Host '=== GATE 2: suite test (gate.ps1) ==='
$gateOut = & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'gate.ps1') -TaskTag gates -MaxDiffLines 2000 2>&1
$gateOut | ForEach-Object { Write-Host $_ }
if ($LASTEXITCODE -ne 0) { throw "GATE2_FAIL | gate exit=$LASTEXITCODE" }

# Gate 3/4 — build ZIP + install isolata + audit
Write-Host '=== GATE 3/4: build ZIP + install isolata + audit ==='
$buildOut = & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $root 'packaging\build_extension.ps1') -Blender $blender 2>&1
$buildOut | ForEach-Object { Write-Host $_ }
if ($LASTEXITCODE -ne 0) { throw "GATE34_BUILD_FAIL | exit=$LASTEXITCODE" }
$zip = Get-ChildItem -Path (Join-Path $root 'dist\auto_copy_transforms_def-*.zip') | Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (-not $zip) { throw 'GATE34_FAIL | ZIP non trovato in dist' }

# Gate 3 — installazione isolata
$installOut = & $py (Join-Path $PSScriptRoot 'install_isolated.py') --zip $zip.FullName --blender $blender 2>&1
$installOut | ForEach-Object { Write-Host $_ }
if ($LASTEXITCODE -ne 0) { throw "GATE3_FAIL | install isolata exit=$LASTEXITCODE" }

# Gate 4 — audit ZIP
$auditOut = & $py (Join-Path $PSScriptRoot 'audit_zip.py') $zip.FullName 2>&1
$auditOut | ForEach-Object { Write-Host $_ }
if ($LASTEXITCODE -ne 0) { throw "GATE4_FAIL | audit exit=$LASTEXITCODE" }

Write-Host "ALL_GATES_OK | zip=$($zip.Name)"
exit 0
