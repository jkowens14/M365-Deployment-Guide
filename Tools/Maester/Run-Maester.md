# Run Maester

## Run the scripted baseline

From the repository root, run:

```powershell
pwsh -File ./Tools/Maester/Run-Baseline.ps1
```

The script checks for PowerShell 7.4+, Maester, and Python 3.9+. It uses the current Microsoft Graph context, connecting with `Connect-Maester` if needed, displays the connected tenant and account, and asks for confirmation before running. If the context lacks required Maester permissions, follow the reconnection steps below before running it. To guard against using the wrong signed-in tenant, optionally provide its tenant ID:

```powershell
pwsh -File ./Tools/Maester/Run-Baseline.ps1 -TenantId "00000000-0000-0000-0000-000000000000"
```

The script runs Maester, moves the new report and companion files into a dated `test-results/` folder, and imports that report into the tenant's Brownfield records. The report's primary domain is the default folder key. If you change the tenant's primary domain and want to keep using its existing workspace, pass that existing folder name with `-TenantKey`; the report can then show the new primary domain while its records continue under the chosen key. You can also use `-TenantKey` when the report has no primary domain. Use the same key on subsequent runs. `-WhatIf` checks the selected tenant without running Maester or changing local files. The script does not change tenant configuration; review Maester errors and findings before deciding on remediation. It prints the dashboard command after a successful import.

## Before running

- Confirm an approved tenant and account.
- Record the run date and Maester version.
- Confirm a report destination outside source control.
- Select a test scope appropriate to license entitlements and permissions.
- Schedule the run to avoid conflicting with tenant changes.

## Run a baseline assessment

```powershell
# Run from the repository root. Verify module and tenant context first.
Get-Module Maester
Get-MgContext

Connect-Maester
$ErrorActionPreference = 'Stop'
$resultsRoot = Join-Path (Get-Location) 'test-results'
New-Item -ItemType Directory -Path $resultsRoot -Force | Out-Null
$runStarted = Get-Date
Invoke-Maester

$report = Get-ChildItem -LiteralPath $resultsRoot -File -Filter 'TestResults-*.json' |
    Where-Object { $_.Name -notlike '*-affected-objects.json' } |
    Where-Object { $_.LastWriteTime -ge $runStarted.AddSeconds(-2) } |
    Sort-Object LastWriteTime -Descending |
    Select-Object -First 1

if (-not $report) {
    throw "Maester completed without a TestResults JSON file in $resultsRoot"
}

$reportData = Get-Content -LiteralPath $report.FullName -Raw | ConvertFrom-Json
$runFolderName = [DateTimeOffset]::Parse($reportData.ExecutedAt).ToLocalTime().ToString('yyyy-MM-dd_HHmmss')
$runFolder = Join-Path $resultsRoot $runFolderName
$suffix = 1
while (Test-Path -LiteralPath $runFolder) {
    $runFolder = Join-Path $resultsRoot "$runFolderName`_$suffix"
    $suffix++
}
New-Item -ItemType Directory -Path $runFolder | Out-Null

$reportPrefix = $report.BaseName
$companionFiles = Get-ChildItem -LiteralPath $resultsRoot -File |
    Where-Object { $_.Name.StartsWith($reportPrefix, [StringComparison]::OrdinalIgnoreCase) }
foreach ($file in $companionFiles) {
    Move-Item -LiteralPath $file.FullName -Destination $runFolder
}

Write-Host "Maester results organized in $runFolder"
```

This keeps the HTML, Markdown, summary, JSON, CSV/Excel (if enabled), and affected-object files together. Each run folder uses the report's execution time, for example `test-results/2026-12-13_223820/`. The command deliberately moves only files sharing the newest report's name prefix. The recent-write check prevents an older report from being moved if the current run did not produce JSON.

If `Invoke-Maester` reports Graph permissions missing, do not treat the test set as passed. Disconnect and reconnect with read-only permissions:

```powershell
Disconnect-MgGraph
Clear-MgContext
Connect-MgGraph -Scopes `
  "Policy.Read.All", `
  "AuditLog.Read.All", `
  "Directory.Read.All", `
  "IdentityRiskyUser.Read.All", `
  "IdentityRiskyServicePrincipal.Read.All", `
  "SecurityEvents.Read.All", `
  "RoleManagement.Read.All", `
  "DeviceManagementConfiguration.Read.All", `
  "DeviceManagementManagedDevices.Read.All"
Connect-Maester
```

After reconnecting successfully, rerun the `Invoke-Maester` and organization steps from the baseline block above. This ensures the new run is moved into its dated folder.

The permissions shown in the screenshot from the failed run include `Directory.Read.All`, `Policy.Read.All`, `AuditLog.Read.All`, `DeviceManagementConfiguration.Read.All`, `DeviceManagementManagedDevices.Read.All`, and related identity-risk and security scopes. Your exact result may vary by Maester version and selected tests.

For workload or automation identities, use the organization-approved certificate or managed identity flow and grant the permissions in Microsoft Entra instead of embedding credentials in a script.

Use Maester's built-in parameters and test selection help to limit a run when a full assessment is not appropriate:

```powershell
Get-Help Invoke-Maester -Detailed
Get-Help Invoke-Maester -Examples
```

## Record the run

Record:

- Tenant ID
- Account or workload identity
- Run start and finish time
- Maester version
- Test scope
- License and permission assumptions
- Output location
- Reviewer

## Interpret results

Maester identifies test outcomes; it does not replace a tenant-wide assessment. For each failure:

1. Confirm that the test applies to the tenant's licensed capabilities.
2. Verify the result in the relevant administrative portal.
3. Determine whether the failed control is a policy gap or a reporting gap.
4. Document evidence and a confidence level.
5. Create a finding and remediation action.

## Repeatability

Run in a consistent environment and with consistent permissions. Capture a baseline result, implement approved changes, rerun the same test scope, and compare evidence.

## Import results into Brownfield

After confirming that the run completed and reviewing any test errors, update the tenant-specific Brownfield records:

```bash
python3 scripts/maester-to-markdown.py
```

The importer searches `test-results/` recursively and reads the newest report by default, including reports in date folders. It archives the report and companion evidence under `Brownfield/Tenants/<primary-domain>/Results/<run-time>/`, and updates that tenant's existing current-state, risk-register, and remediation-tracker documents under `Assessments/`. See [Analyze-Maester.md](Analyze-Maester.md) for the comparison and review behavior.