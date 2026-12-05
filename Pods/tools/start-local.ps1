param()
$ErrorActionPreference = 'Stop'
$podsRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$python = Join-Path $podsRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'Chua co moi truong Python cua Pods. Xem Pods/README.md.' }
& (Join-Path $PSScriptRoot 'postgres-local.ps1') start
if ($LASTEXITCODE -ne 0) { throw 'Khong khoi dong duoc PostgreSQL local cua Pods.' }
Push-Location (Join-Path $podsRoot 'backend')
try {
  & $python -m uvicorn pods.local_web:app --host 127.0.0.1 --port 8765 --no-access-log
  exit $LASTEXITCODE
} finally { Pop-Location }
