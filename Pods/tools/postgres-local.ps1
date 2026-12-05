param([ValidateSet('start', 'stop', 'status')][string]$Action = 'start')
$ErrorActionPreference = 'Stop'
$podsRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$link = Join-Path $env:USERPROFILE 'AppData\Local\Temp\pods-local-workspace-link'
$pgCtl = 'C:\Program Files\PostgreSQL\18\bin\pg_ctl.exe'
if (-not (Test-Path -LiteralPath $pgCtl)) { throw 'PostgreSQL 18 executable not found.' }
if (Test-Path -LiteralPath $link) {
  $item = Get-Item -LiteralPath $link -Force
  if ($item.LinkType -ne 'Junction' -or $item.Target[0].TrimEnd('\') -ine $podsRoot.TrimEnd('\')) {
    throw 'Temporary junction does not point to the Pods directory.'
  }
} else {
  New-Item -ItemType Junction -Path $link -Target $podsRoot | Out-Null
}
$data = Join-Path $link '.runtime\pgdata'
$log = Join-Path $link '.runtime\postgres.log'
if (-not (Test-Path -LiteralPath (Join-Path $data 'PG_VERSION'))) { throw 'Pods PostgreSQL data directory not found.' }
if ($Action -eq 'start') {
  & $pgCtl -D $data status *> $null
  if ($LASTEXITCODE -eq 0) { Write-Output 'Pods PostgreSQL is already running.'; exit 0 }
  & $pgCtl -D $data -l $log -o '-h 127.0.0.1 -p 25432' -w start
} elseif ($Action -eq 'stop') {
  & $pgCtl -D $data -m fast -w stop
} else {
  & $pgCtl -D $data status
}
exit $LASTEXITCODE
