<#
.SYNOPSIS
  Runs both projects end to end from the repository root.
.PARAMETER Synthetic
  Offline run on synthetic data only (no network, no API budget used).
.NOTES
  The real run calls the OpenAlex and Crossref APIs (about $0.063 of the keyless
  OpenAlex daily budget, including $0.008 for the ISS-01 truncation flags, and about
  110 Crossref requests). It resumes from
  checkpoints if interrupted. It never publishes anything.
#>
param([switch]$Synthetic)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$py = Join-Path $root ".venv\Scripts\python.exe"

function Invoke-Step([string]$label, [string[]]$arguments) {
    Write-Host "==> $label"
    & $py @arguments
    if ($LASTEXITCODE -ne 0) { throw "Step failed: $label (exit $LASTEXITCODE)" }
}

Invoke-Step "tests" @("-m", "pytest", "-q")
if ($Synthetic) {
    Invoke-Step "P1 synthetic" @("-m", "oa_bc.pipeline", "synthetic")
    Invoke-Step "P2 synthetic" @("-m", "cr_audit.pipeline", "synthetic")
    exit 0
}
Invoke-Step "P1 collect"  @("-m", "oa_bc.pipeline", "collect")
Invoke-Step "P1 counts"   @("-m", "oa_bc.pipeline", "counts")
Invoke-Step "P1 recover"  @("-m", "oa_bc.pipeline", "recover")
Invoke-Step "P1 process"  @("-m", "oa_bc.pipeline", "process")
Invoke-Step "P1 analyze"  @("-m", "oa_bc.pipeline", "analyze")
Invoke-Step "P1 process-v1 (Project 2 frame)" @("-m", "oa_bc.pipeline", "process-v1")
Invoke-Step "P2 sample"   @("-m", "cr_audit.pipeline", "sample")
Invoke-Step "P2 fetch"    @("-m", "cr_audit.pipeline", "fetch")
Invoke-Step "P2 compare"  @("-m", "cr_audit.pipeline", "compare")
Invoke-Step "notebooks"   @("scripts/build_notebooks.py", "--execute")
Invoke-Step "audit"       @("scripts/workspace_audit.py")
