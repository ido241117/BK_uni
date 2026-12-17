param()
$ErrorActionPreference = 'Stop'
$podsRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$python = Join-Path $podsRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'Chua co moi truong Python cua Pods. Xem Pods/README.md.' }
& (Join-Path $PSScriptRoot 'postgres-local.ps1') start
if ($LASTEXITCODE -ne 0) { throw 'Khong khoi dong duoc PostgreSQL local cua Pods.' }
& $python (Join-Path $PSScriptRoot 'run_local.py')
exit $LASTEXITCODE
