param(
    [ValidateSet('greedy', 'cpsat', 'clingo')]
    [string]$Solver = 'greedy'
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$python = Join-Path $root '..\.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { $python = Join-Path $root '.venv\Scripts\python.exe' }
if (-not (Test-Path -LiteralPath $python)) { throw 'Install Pods Python dependencies first.' }
$previous = @($env:SOLVER_API_URL, $env:SOLVER_API_KEY, $env:PODS_SOLVER)
try {
    $env:SOLVER_API_URL = 'https://pods-solver-486506245629.asia-southeast1.run.app'
    $env:SOLVER_API_KEY = gcloud.cmd secrets versions access 1 --secret pods-solver-key --project plucky-paratext-517215-m1
    if ($LASTEXITCODE -ne 0 -or -not $env:SOLVER_API_KEY) { throw 'Cannot read pods-solver-key from Secret Manager.' }
    $env:PODS_SOLVER = $Solver
    & $python (Join-Path $PSScriptRoot 'run_local.py')
    if ($LASTEXITCODE -ne 0) { throw 'Local Pods stopped with an error.' }
} finally {
    $env:SOLVER_API_URL, $env:SOLVER_API_KEY, $env:PODS_SOLVER = $previous
}
