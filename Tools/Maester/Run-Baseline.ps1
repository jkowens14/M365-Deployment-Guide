[CmdletBinding(SupportsShouldProcess, ConfirmImpact = 'High')]
param(
    [string]$TenantId,
    [string]$TenantKey,
    [string]$SharePointClientId,
    [string]$SharePointAdminUrl,
    [switch]$UseDeviceCode
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$repositoryRoot = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$resultsRoot = Join-Path $repositoryRoot 'test-results'
$importer = Join-Path $repositoryRoot 'scripts/maester-to-markdown.py'
$mfaCoverageCollector = Join-Path $PSScriptRoot 'Collect-MfaCoverage.ps1'
$discoveryCollector = Join-Path $PSScriptRoot 'Collect-Discovery.ps1'
. $mfaCoverageCollector
. $discoveryCollector
$originalLocation = Get-Location

try {
    if ($PSVersionTable.PSVersion -lt [version]'7.4') {
        throw 'PowerShell 7.4 or newer is required. See Tools/Maester/Install-Maester.md.'
    }

    foreach ($commandName in @(
        'Invoke-Maester',
        'Connect-Maester',
        'Get-MgContext',
        'Get-MgEnvironment',
        'Invoke-MgGraphRequest'
    )) {
        if (-not (Get-Command $commandName -ErrorAction SilentlyContinue)) {
            throw "Required command '$commandName' was not found. Install Maester and its dependencies first."
        }
    }

    if (-not (Test-Path -LiteralPath $importer -PathType Leaf)) {
        throw "Maester importer not found: $importer"
    }
    if ($SharePointAdminUrl -and -not $SharePointClientId) {
        throw '-SharePointAdminUrl requires -SharePointClientId.'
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
    if ($TenantId -and $graphContext -and $graphContext.TenantId -ne $TenantId) {
        throw "Connected tenant ID '$($graphContext.TenantId)' does not match expected tenant ID '$TenantId'."
    }

    Write-Host 'Connecting to all supported Microsoft 365 services for a comprehensive Maester run...'
    $connectParameters = @{
        Service = 'All'
        IncludePreview = $true
    }
    if ($TenantId) {
        $connectParameters.TenantId = $TenantId
    }
    if ($SharePointClientId) {
        $connectParameters.SharePointClientId = $SharePointClientId
    }
    if ($SharePointAdminUrl) {
        $connectParameters.SharePointAdminUrl = $SharePointAdminUrl
    }
    if ($UseDeviceCode) {
        $connectParameters.UseDeviceCode = $true
        Write-Host 'Using device-code authentication for Microsoft Graph and Azure. Security Defaults may block this sign-in flow.'
    }
    else {
        Write-Host 'Using interactive browser authentication. Use -UseDeviceCode only if your tenant allows device-code sign-in.'
    }
    Connect-Maester @connectParameters
    $graphContext = Get-MgContext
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
    $tenantSnapshot = $null
    $tenantSnapshotFailureReason = $null
    $graphBaseUri = $null
    try {
        $graphEnvironment = Get-MgEnvironment -Name $graphContext.Environment
        if (-not $graphEnvironment -or -not $graphEnvironment.GraphEndpoint) {
            throw "Could not determine the Microsoft Graph endpoint for '$($graphContext.Environment)'."
        }
        $graphBaseUri = $graphEnvironment.GraphEndpoint
        $tenantSnapshot = Get-MfaCoverageSummary `
            -TenantId $graphContext.TenantId `
            -GraphBaseUri $graphBaseUri
    }
    catch [System.Management.Automation.RuntimeException] {
        $diagnostic = $_.Exception.Message
        if ($diagnostic -match '(?i)\b(403|Forbidden)\b') {
            $tenantSnapshotFailureReason = 'Microsoft Graph returned Forbidden. Verify AuditLog.Read.All admin consent ' +
                'and assign the signed-in user a supported Entra role; see the runner warning.'
        }
        else {
            $tenantSnapshotFailureReason = (
                'The aggregate tenant snapshot could not be collected; see the runner warning for details.'
            )
        }
        Write-Warning (
            "The tenant snapshot is unavailable; the Maester run will continue and its report " +
                "will still be imported. Diagnostic: $diagnostic"
        )
    }

    $tenantDiscovery = $null
    if ($graphBaseUri) {
        try {
            $tenantDiscovery = Get-TenantDiscoverySnapshot `
                -TenantId $graphContext.TenantId `
                -GraphBaseUri $graphBaseUri
        }
        catch {
            Write-Warning (
                'The discovery inventory could not be collected; Maester results will still be imported. ' +
                    "Diagnostic: $($_.Exception.Message)"
            )
        }
    }

    $runStarted = Get-Date
    Write-Host "Running comprehensive Maester checks against $target, including long-running tests, preview tests, and enabled installed packs. This script does not change tenant settings."
    Invoke-Maester -AllPacks -IncludeLongRunning -IncludePreview

    $report = Get-ChildItem -LiteralPath $resultsRoot -File -Filter 'TestResults-*.json' |
        Where-Object {
            $_.Name -notlike '*-affected-objects.json' -and
            $_.Name -notlike '*-mfa-coverage.json' -and
            $_.Name -notlike '*-tenant-snapshot.json'
        } |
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

    $tenantSnapshotPath = Join-Path $runFolder "$reportPrefix-tenant-snapshot.json"
    if ($tenantSnapshot) {
        $snapshotToWrite = $tenantSnapshot
    }
    else {
        $snapshotToWrite = [pscustomobject][ordered]@{
            SchemaVersion = 1
            Status = 'Unavailable'
            TenantId = $graphContext.TenantId
            GeneratedAtUtc = [DateTimeOffset]::UtcNow.ToString('o')
            Population = 'Enabled member users'
            FailureReason = $tenantSnapshotFailureReason
        }
    }
    if ($tenantDiscovery) {
        $snapshotToWrite | Add-Member -NotePropertyName Discovery -NotePropertyValue $tenantDiscovery
    }
    $snapshotToWrite | ConvertTo-Json -Depth 12 |
        Set-Content -LiteralPath $tenantSnapshotPath -Encoding utf8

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
