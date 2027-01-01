# Uses only the already installed .venv. Works from outside the checkout.
[CmdletBinding()]
param(
    [ValidateNotNullOrEmpty()][string]$SpecRoot = 'specs',
    [ValidateNotNullOrEmpty()][string]$OutputRoot = 'dist'
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$bin = Join-Path $root '.venv\Scripts'

function Invoke-LoomGate {
    param([string]$Program, [string[]]$Arguments)
    $exe = Join-Path $bin "$Program.exe"
    if (-not (Test-Path -LiteralPath $exe -PathType Leaf)) {
        throw "Missing $exe. Install .[dev] in the project .venv first."
    }
    Write-Host ("`n> $Program " + ($Arguments -join ' '))
    & $exe @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "$Program exited with $LASTEXITCODE"
    }
}

$settings = @{
    PYTHONUTF8 = '1'
    PYTHONIOENCODING = 'utf-8'
    PYTHONNOUSERSITE = '1'
    MPLBACKEND = 'Agg'
    MPLCONFIGDIR = (Join-Path $root 'workspace\mpl')
    PIP_NO_INDEX = '1'
    UV_OFFLINE = '1'
}
$previous = @{}
Push-Location -LiteralPath $root
try {
    foreach ($key in $settings.Keys) {
        $previous[$key] = [Environment]::GetEnvironmentVariable($key, 'Process')
        [Environment]::SetEnvironmentVariable($key, $settings[$key], 'Process')
    }
    New-Item -ItemType Directory -Force -Path $settings.MPLCONFIGDIR | Out-Null
    Invoke-LoomGate 'ruff' @('check', 'src', 'tests')
    Invoke-LoomGate 'mypy' @('src')
    Invoke-LoomGate 'pytest' @('-v', '--cov=loom_cog', '--cov-report=term-missing')
    Invoke-LoomGate 'python' @('-m', 'coverage', 'json', '-o', 'workspace/coverage.json')
    # Keep the checked-in profile as the regression baseline. Any supplied
    # measurements then drive the actual order, twin and downstream audit.
    $profileArgs = @()
    $outputArgs = @()
    $auditArgs = @()
    if ($SpecRoot -ne 'specs') {
        $profileArgs = @('--specs', $SpecRoot)
    }
    if ($OutputRoot -ne 'dist') {
        $outputArgs = @('--output', $OutputRoot)
        $auditArgs = @('--root', $OutputRoot)
    }
    $couponOutput = Join-Path $root 'workspace\verify_coupon'
    if (Test-Path -LiteralPath $couponOutput) {
        Remove-Item -LiteralPath $couponOutput -Recurse -Force
    }
    Invoke-LoomGate 'loom-cog' (@('validate-specs') + $profileArgs)
    Invoke-LoomGate 'loom-cog' (@('coupon', '--process', 'taobao_fdm_petg', '--output', $couponOutput) + $profileArgs)
    Invoke-LoomGate 'loom-cog' (@('build', '--all', '--process', 'taobao_fdm_petg', '--export-twin') + $profileArgs + $outputArgs)
    Invoke-LoomGate 'python' (@('scripts/audit_release.py') + $profileArgs + $auditArgs)
    Write-Host 'All Loom Cog gates passed.'
}
finally {
    foreach ($key in $previous.Keys) {
        [Environment]::SetEnvironmentVariable($key, $previous[$key], 'Process')
    }
    Pop-Location
}
