# Build main.tex into Latex\build\ (all aux/log/toc/bbl/pdf stay in that folder).
# Usage: powershell -File build.ps1        (from the Latex folder)
#        powershell -File build.ps1 -Clean (delete build\ first)
param([switch]$Clean)

$ErrorActionPreference = 'Stop'
$out = Join-Path $PSScriptRoot 'build'

if ($Clean -and (Test-Path $out)) { Remove-Item $out -Recurse -Force }
# \include writes contents/<name>.aux, so the subdirectory must exist in advance.
New-Item -ItemType Directory -Force -Path $out, (Join-Path $out 'contents') | Out-Null

Push-Location $PSScriptRoot
try {
    foreach ($step in 1..4) {
        if ($step -eq 2) {
            # bibliography pass: must run inside build\ because main.aux uses
            # \@input{contents/...}. BIBINPUTS points back to references.bib.
            $env:BIBINPUTS = $PSScriptRoot
            Push-Location $out
            try { bibtex main | Out-Null } finally { Pop-Location; Remove-Item Env:BIBINPUTS }
        } else {
            pdflatex -interaction=nonstopmode -output-directory=build main.tex | Out-Null
        }
    }
} finally {
    Pop-Location
}

# MiKTeX exits non-zero even on success (update nag), so judge by the log.
$log = Get-Content (Join-Path $out 'main.log') -Raw
if ($log -notmatch 'Output written on .*main\.pdf') {
    Write-Host 'BUILD FAILED. Check build\main.log for errors.'
    exit 1
}
if ($log -match '(?m)^!') {
    Write-Host 'Build finished WITH ERRORS. Check build\main.log:'
    Select-String -Path (Join-Path $out 'main.log') -Pattern '^!' | ForEach-Object { $_.Line }
    exit 1
}
if ($log -match 'undefined references|Citation .* undefined') {
    Write-Host 'Warning: undefined references or citations remain.'
}
Write-Host "OK: build\main.pdf"
