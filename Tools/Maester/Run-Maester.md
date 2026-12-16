# Run Maester

## Collect discovery without Maester

To update tenant discovery without running the Maester test suite, use the standalone [Collect-TenantDiscovery.ps1](Collect-TenantDiscovery.ps1) command from the repository root:

```powershell
pwsh -File ./Tools/Maester/Collect-TenantDiscovery.ps1 `
  -TenantId "<tenant-guid>"
```

It verifies the connected tenant, stores timestamped evidence under the ignored `Brownfield/Tenants/<tenant-key>/Discovery/Evidence/` folder, and refreshes the generated worksheet sections. It also generates aggregate CSV/JSON summaries, default policy/configuration JSON, a tenant profile draft, and an evidence-linked current-state/gap review. The managed **Discovery Evidence Review** section is automatically refreshed during both standalone discovery and Maester imports; potential gaps remain prompts for human validation and do not set gap status, priority, owner, accepted risk, or remediation. User, device, MFA-registration, group, and directory-role-member identifier exports require `-IncludeDetailedData` and must remain in approved restricted storage. See the [Discovery Process](../../Brownfield/Assessment-Framework/Discovery-Process.md) for output details, permissions, and limitations.

## Run the scripted baseline

From the repository root, run:

```powershell
pwsh -File ./Tools/Maester/Run-Baseline.ps1
```

The script checks for PowerShell 7.4+, Maester, and Python 3.9+. It uses `Connect-Maester -Service All -IncludePreview` to connect all supported Microsoft 365 services, displays the connected tenant and account, and asks for confirmation before running. By default, it uses interactive browser authentication. This is important for tenants with Security Defaults, which block device-code authentication. Pass `-UseDeviceCode` only when your tenant permits that flow. The comprehensive run includes Maester's long-running and preview tests and installed packs enabled by the Maester configuration, so it may take substantially longer and require additional service-specific consent or modules. If a service cannot connect, review Maester's connection summary and test errors; do not treat an incomplete run as a pass. To guard against using the wrong signed-in tenant, optionally provide its tenant ID:

The baseline tries `python3` and then `python` applications on `PATH` until it finds a working Python 3.9 or later. This includes trying another installation when a Windows Store alias is not usable. See [Install Maester](Install-Maester.md) if no compatible interpreter is found.

```powershell
pwsh -File ./Tools/Maester/Run-Baseline.ps1 -TenantId "00000000-0000-0000-0000-000000000000"
```

For SharePoint Online, create or obtain an organization-approved PnP Entra app and provide its client ID. The admin URL can be auto-discovered, or supplied explicitly:

```powershell
pwsh -File ./Tools/Maester/Run-Baseline.ps1 `
  -SharePointClientId "<app-client-id>" `
  -SharePointAdminUrl "https://contoso-admin.sharepoint.com"
```

The app must have the delegated SharePoint permission required by Maester and organizational approval. Do not use an app registration or consent that has not been approved by your Entra/SharePoint administrator.

Before the long Maester run, the script collects a read-only aggregate Microsoft Graph tenant snapshot. It then runs Maester, moves the report and companion files into a dated `test-results/` folder, and imports both into the tenant's Brownfield records. The `-tenant-snapshot.json` companion contains counts only, not account, group, or device identifiers. It includes enabled member, guest, and disabled account counts; verified/default domain counts; Conditional Access policy states and MFA targeting; Intune managed-device counts by operating system, compliance, and encryption state; the latest Microsoft Secure Score; and the count of Microsoft 365 groups provisioned for Teams. This is supporting inventory, not a complete configuration audit or proof that a control is effective. Domain, Intune, Secure Score, and Teams requests are isolated, so a failed source is marked unavailable without discarding other collected sections. Directory and Conditional Access reads support the core identity/MFA snapshot; a failure in either may mark the core snapshot unavailable, but does not stop or invalidate the Maester report. If the tenant lacks an Entra ID P1/P2 license for the MFA registration-details endpoint, registration counts are marked unavailable but Conditional Access policy-target coverage is still collected; after licensing is added, the next run will automatically include registration counts. The report's primary domain is the default folder key. If you change the tenant's primary domain and want to keep using its existing workspace, pass that existing folder name with `-TenantKey`; the report can then show the new primary domain while its records continue under the chosen key. You can also use `-TenantKey` when the report has no primary domain. Use the same key on subsequent runs. `-WhatIf` checks the selected tenant without running Maester or changing local files. The script does not change tenant configuration; review Maester errors and findings before deciding on remediation. It prints the dashboard command after a successful import.

The comprehensive invocation runs `Invoke-Maester -AllPacks -IncludeLongRunning -IncludePreview`: this adds long-running and preview tests and runs installed Maester packs unless the configuration disables them. `Connect-Maester -Service All` covers Microsoft Graph, Azure, Exchange Online, Security & Compliance, Teams, SharePoint Online, and Dataverse. Active Directory, Azure DevOps, GitHub, and other non-Microsoft 365 services are not included; connect those explicitly only if they are in scope. The collector uses read-only Graph requests. `AuditLog.Read.All` supplies registration details and requires admin consent; the signed-in user must also have a supported Entra role, such as Reports Reader, Security Reader, Security Administrator, or Global Reader. `Directory.Read.All`, `Policy.Read.All`, and `RoleManagement.Read.All` support enabled-user, Conditional Access policy, group, and directory-role targeting reads. Intune inventory and Secure Score can require additional approved Graph read permissions. Missing permissions or unavailable service data are shown per section in the snapshot; review those statuses rather than interpreting missing data as zero. If collection fails because consent is missing, reconnect with approved read-only scopes and rerun. The matrix distinguishes registration/capability from Conditional Access policy targeting: assignment coverage is not proof that every sign-in is challenged, because policy conditions may narrow applicability. Authentication-strength policies are reported separately and are not included in the explicit built-in `mfa` grant count.

On macOS, Maester may report Security & Compliance as unavailable because the Exchange Online module's `Connect-IPPSSession` connection is not supported on macOS. Run from a supported Windows PowerShell environment if Security & Compliance coverage is required. The Exchange Online connection itself can fail for other reasons; capture the full connector error and verify the account has the required Exchange roles plus a valid Exchange Online service. The MicrosoftTeams module may also have platform-specific native dependencies; use a supported Windows environment if its connector fails to load on macOS.

Install optional service modules when their connector reports `Not installed`:

```powershell
Install-Module Az.Accounts -Scope CurrentUser
Install-Module MicrosoftTeams -Scope CurrentUser
```

The run also creates tenant-specific copies of all nine Markdown documents in `Brownfield/Tenants/<tenant-key>/Discovery/`. Discovery adds aggregate organization/domain, subscribed-license, active directory-role assignment, Intune policy, Teams visibility, and SharePoint site data. It also reads mailbox counts from an already connected Exchange Online session and subscription/resource counts from an already connected Azure PowerShell context. It does not initiate separate Exchange or Azure sign-ins. No user, device, group, site, mailbox, subscription, or resource identifiers are written to the discovery snapshot. Each unavailable service is labeled with a reason; the files distinguish collected inventory from qualitative checks that still require an assessor.

The local dashboard's **Discovery assessment** tab lets an assessor edit the tenant Markdown files. On later imports, only the marked `Automated Discovery` block is refreshed; notes and edits elsewhere are preserved. In addition to the baseline's existing consent, discovery may require `Organization.Read.All`, `LicenseAssignment.Read.All`, `RoleManagement.Read.Directory`, `DeviceManagementConfiguration.Read.All`, and `Group.Read.All`. Tenant-wide SharePoint site inventory requires an approved app-only Graph connection with the `Sites.Read.All` application permission; delegated Graph sign-in does not support that endpoint. Exchange requires an established Exchange Online connection with recipient read access. Azure requires an established Azure PowerShell context and Reader access to each subscription. These are read-only requests; obtain organizational approval before consenting to additional scopes or roles.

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

Connect-Maester -Service All -IncludePreview
$ErrorActionPreference = 'Stop'
$resultsRoot = Join-Path (Get-Location) 'test-results'
New-Item -ItemType Directory -Path $resultsRoot -Force | Out-Null
$runStarted = Get-Date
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

If `Invoke-Maester` reports Graph permissions missing, do not treat the test set as passed. Disconnect and reconnect with read-only permissions. Use the normal interactive browser flow unless your tenant explicitly allows device-code authentication:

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
Connect-Maester -Service All -IncludePreview
```

After reconnecting successfully, rerun the `Invoke-Maester` and organization steps from the baseline block above. This ensures the new run is moved into its dated folder.

The permissions shown in the screenshot from the failed run include `Directory.Read.All`, `Policy.Read.All`, `AuditLog.Read.All`, `DeviceManagementConfiguration.Read.All`, `DeviceManagementManagedDevices.Read.All`, and related identity-risk and security scopes. Your exact result may vary by Maester version and selected tests.

For workload or automation identities, use the organization-approved certificate or managed identity flow and grant the permissions in Microsoft Entra instead of embedding credentials in a script.

Use Maester's built-in parameters and test selection help to limit a run when a comprehensive assessment is not appropriate:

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