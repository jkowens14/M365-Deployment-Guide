[CmdletBinding(SupportsShouldProcess, ConfirmImpact = 'High')]
param(
    [string]$TenantId,
    [string]$TenantKey
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$repositoryRoot = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$resultsRoot = Join-Path $repositoryRoot 'test-results'
$importer = Join-Path $repositoryRoot 'scripts/maester-to-markdown.py'
$originalLocation = Get-Location

try {
    if ($PSVersionTable.PSVersion -lt [version]'7.4') {
        throw 'PowerShell 7.4 or newer is required. See Tools/Maester/Install-Maester.md.'
    }

    foreach ($commandName in @('Invoke-Maester', 'Connect-Maester', 'Get-MgContext')) {
        if (-not (Get-Command $commandName -ErrorAction SilentlyContinue)) {
            throw "Required command '$commandName' was not found. Install Maester and its dependencies first."
        }
    }

    if (-not (Test-Path -LiteralPath $importer -PathType Leaf)) {
        throw "Maester importer not found: $importer"
    }

    $python = Get-Command python3 -ErrorAction SilentlyContinue
    if (-not $python) {
        $python = Get-Command python -ErrorAction SilentlyContinue
    }
    if (-not $python -or $python.CommandType -ne 'Application') {
        throw 'Python 3.9 or newer was not found as python3 or python.'
    }
    $pythonVersionOutput = & $python.Source --version 2>&1
    if ($LASTEXITCODE -ne 0) {
        throw "Could not determine the Python version using $($python.Source)."
    }
    $pythonVersionMatch = [regex]::Match(
        [string]$pythonVersionOutput,
        '^Python (?<major>\d+)\.(?<minor>\d+)'
    )
    if (
        -not $pythonVersionMatch.Success -or
        [int]$pythonVersionMatch.Groups['major'].Value -lt 3 -or
        (
            [int]$pythonVersionMatch.Groups['major'].Value -eq 3 -and
            [int]$pythonVersionMatch.Groups['minor'].Value -lt 9
        )
    ) {
        throw "Python 3.9 or newer is required. Found: $pythonVersionOutput"
    }

    $graphContext = Get-MgContext
    if (-not $graphContext) {
        Write-Host 'No Microsoft Graph context found. Connecting with Maester...'
        Connect-Maester
        $graphContext = Get-MgContext
    }
    if (-not $graphContext -or -not $graphContext.TenantId) {
        throw 'Could not determine the connected Microsoft Entra tenant. Connect-Maester and try again.'
    }
    if ($TenantId -and $graphContext.TenantId -ne $TenantId) {
        throw "Connected tenant ID '$($graphContext.TenantId)' does not match expected tenant ID '$TenantId'."
    }

    $account = if ($graphContext.Account) { $graphContext.Account } else { 'workload identity' }
    $target = "tenant $($graphContext.TenantId), account $account"
    if (-not $PSCmdlet.ShouldProcess($target, 'Run Maester and update local Brownfield records')) {
        return
    }

    Set-Location -LiteralPath $repositoryRoot
    New-Item -ItemType Directory -Path $resultsRoot -Force | Out-Null
    $runStarted = Get-Date
    Write-Host "Running Maester against $target. Maester performs assessment checks; this script does not change tenant settings."
    Invoke-Maester

    $report = Get-ChildItem -LiteralPath $resultsRoot -File -Filter 'TestResults-*.json' |
        Where-Object { $_.Name -notlike '*-affected-objects.json' } |
        Where-Object { $_.LastWriteTime -ge $runStarted.AddSeconds(-2) } |
        Sort-Object LastWriteTime -Descending |
        Select-Object -First 1

    if (-not $report) {
        throw "Maester completed without a new TestResults JSON file in $resultsRoot. No older report was imported."
    }

    $reportData = Get-Content -LiteralPath $report.FullName -Raw | ConvertFrom-Json
    $tenantContextProperty = $reportData.PSObject.Properties['TenantContext']
    $reportDomain = ''
    if ($tenantContextProperty -and $tenantContextProperty.Value) {
        $primaryDomainProperty = $tenantContextProperty.Value.PSObject.Properties['PrimaryDomain']
        if ($primaryDomainProperty) {
            $reportDomain = [string]$primaryDomainProperty.Value
        }
    }
    if ($TenantKey -and $reportDomain -and $TenantKey -ine $reportDomain) {
        Write-Warning "Using stable workspace key '$TenantKey' although the report primary domain is '$reportDomain'."
    }
    if (-not $TenantKey -and -not $reportDomain) {
        throw 'The Maester report has no primary domain. Rerun with -TenantKey and a stable tenant alias.'
    }

    $executedAtProperty = $reportData.PSObject.Properties['ExecutedAt']
    if (-not $executedAtProperty -or [string]::IsNullOrWhiteSpace([string]$executedAtProperty.Value)) {
        throw 'Maester report is missing ExecutedAt.'
    }
    try {
        $executedAt = [DateTimeOffset]::Parse([string]$executedAtProperty.Value)
        $runFolderName = $executedAt.ToLocalTime().ToString('yyyy-MM-dd_HHmmss')
    }
    catch [System.FormatException] {
        throw "Maester report has an invalid ExecutedAt value: $($executedAtProperty.Value)"
    }

    $runFolder = Join-Path $resultsRoot $runFolderName
    $suffix = 1
    while (Test-Path -LiteralPath $runFolder) {
        $runFolder = Join-Path $resultsRoot "$runFolderName`_$suffix"
        $suffix++
    }
    New-Item -ItemType Directory -Path $runFolder | Out-Null

    $reportPrefix = $report.BaseName
    $companionFiles = Get-ChildItem -LiteralPath $resultsRoot -File |
        Where-Object {
            $_.Name.StartsWith($reportPrefix, [StringComparison]::OrdinalIgnoreCase)
        }
    foreach ($file in $companionFiles) {
        Move-Item -LiteralPath $file.FullName -Destination $runFolder
    }
    $archivedReport = Join-Path $runFolder $report.Name
    if (-not (Test-Path -LiteralPath $archivedReport -PathType Leaf)) {
        throw "Maester report was not archived as expected: $archivedReport"
    }

    $importArguments = @($importer, $archivedReport)
    if ($TenantKey) {
        $importArguments += @('--tenant-key', $TenantKey)
    }
    & $python.Source @importArguments
    if ($LASTEXITCODE -ne 0) {
        throw "Maester importer failed with exit code $LASTEXITCODE. The report remains in $runFolder."
    }

    Write-Host "Maester run archived in: $runFolder"
    Write-Host 'Review test errors and findings before making remediation decisions.'
    $resolvedTenantKey = if ($TenantKey) { $TenantKey } else { $reportDomain }
    Write-Host "To edit the tracker, run: python3 scripts/remediation-dashboard.py --tenant-key $resolvedTenantKey"
}
finally {
    Set-Location -LiteralPath $originalLocation
}
