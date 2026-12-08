param(
    [Parameter(Mandatory = $true)]
    [string]$RepoPath
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path -LiteralPath $RepoPath -PathType Container)) {
    throw "Repository folder not found: $RepoPath"
}

$repo = (Resolve-Path -LiteralPath $RepoPath).Path
$branch = (& git -C $repo branch --show-current 2>$null).Trim()
if ($LASTEXITCODE -ne 0 -or $branch -ne "main2") {
    throw "Safety stop: the target repository must be checked out on branch 'main2'. Current branch: '$branch'."
}

$porcelain = & git -C $repo status --porcelain
if ($LASTEXITCODE -ne 0) {
    throw "Could not read Git status for $repo"
}
if (($porcelain | Out-String).Trim()) {
    throw "Safety stop: the working tree is not clean. Commit or stash your existing changes before applying this overlay."
}

$overlayRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$relativePaths = @(
    "backend/app/crypto/qkd_channel.py",
    "backend/app/crypto/qkd_simulator.py",
    "backend/app/crypto/etsi_kme_client.py",
    "backend/app/crypto/failover_monitor.py",
    "backend/app/crypto/priority_scheduler.py",
    "backend/app/crypto/qkd_reservation.py",
    "backend/app/crypto/hybrid_kms.py",
    "backend/app/crypto/providers/qkd_provider.py",
    "backend/tests/cryptography/test_phase2_qkd.py",
    "backend/.env.phase2.example",
    "docs/phase2-qkd-hybrid.md",
    "PHASE2-OVERLAY-README.md",
    "UPSTREAM-MERGE-MAP.md",
    "SOURCES-AND-ENGINEERING-NOTES.md",
    "VALIDATION-REPORT.md",
    "APPLY-OVERLAY-TO-MAIN2.ps1"
)

$replacementPath = "backend/app/crypto/providers/qkd_provider.py"
$replacementTarget = Join-Path $repo $replacementPath
if (-not (Test-Path -LiteralPath $replacementTarget -PathType Leaf)) {
    throw "Expected Phase 1 QKD placeholder was not found: $replacementTarget"
}
$existingProvider = Get-Content -LiteralPath $replacementTarget -Raw
if ($existingProvider -notmatch "Explicitly unconfigured Phase 2 QKD KeyProvider placeholder") {
    throw "Safety stop: qkd_provider.py does not match the expected Phase 1 placeholder. Review it manually; no files were copied."
}

# Check every add-path before copying, so the script cannot silently overwrite
# an existing file other than the one explicitly approved placeholder above.
foreach ($relativePath in $relativePaths) {
    $source = Join-Path $overlayRoot $relativePath
    $destination = Join-Path $repo $relativePath
    if (-not (Test-Path -LiteralPath $source -PathType Leaf)) {
        throw "Overlay file is missing: $source"
    }
    if ($relativePath -ne $replacementPath -and (Test-Path -LiteralPath $destination)) {
        throw "Safety stop: destination already exists: $destination. Review the existing file before applying."
    }
}

foreach ($relativePath in $relativePaths) {
    $source = Join-Path $overlayRoot $relativePath
    $destination = Join-Path $repo $relativePath
    $destinationDirectory = Split-Path -Parent $destination
    New-Item -ItemType Directory -Force -Path $destinationDirectory | Out-Null
    Copy-Item -LiteralPath $source -Destination $destination -Force
    Write-Host "Applied: $relativePath"
}

Write-Host ""
Write-Host "Phase 2 overlay copied to branch main2. No commit or push was performed."
Write-Host "Review next: git -C `"$repo`" status"
Write-Host "Run tests from backend: python -m pytest tests/cryptography/test_phase2_qkd.py -q"
