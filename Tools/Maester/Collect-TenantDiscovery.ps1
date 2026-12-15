<#
.SYNOPSIS
Collects tenant discovery evidence without running Maester tests.

.DESCRIPTION
Collects the project's aggregate Graph inventory, writes a timestamped evidence
package under the ignored tenant workspace, and refreshes the generated sections
of that tenant's discovery worksheets. Aggregate CSV reports and policy/config
exports are collected by default. Identifier-level exports require the explicit
-IncludeDetailedData switch.
#>

[CmdletBinding(SupportsShouldProcess, ConfirmImpact = 'High')]
param(
    [Parameter(Mandatory)]
    [ValidatePattern('^[0-9a-fA-F]{8}-([0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}$')]
    [string]$TenantId,

    [string]$TenantKey,

    [string]$TenantRoot = (Join-Path $PSScriptRoot '..\..\Brownfield\Tenants'),

    [switch]$UseDeviceCode,

    [switch]$IncludeDetailedData
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$repositoryRoot = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$importer = Join-Path $repositoryRoot 'scripts/discovery-to-markdown.py'
. (Join-Path $PSScriptRoot 'Collect-MfaCoverage.ps1')
. (Join-Path $PSScriptRoot 'Collect-Discovery.ps1')

foreach ($commandName in @('Connect-MgGraph', 'Get-MgContext', 'Get-MgEnvironment', 'Invoke-MgGraphRequest')) {
    if (-not (Get-Command $commandName -ErrorAction SilentlyContinue)) {
        throw "Required command '$commandName' was not found. Install Microsoft.Graph.Authentication first."
    }
}
if (-not (Test-Path -LiteralPath $importer -PathType Leaf)) {
    throw "Discovery importer not found: $importer"
}

$python = Get-Command python3 -ErrorAction SilentlyContinue
if (-not $python) {
    $python = Get-Command python -ErrorAction SilentlyContinue
}
if (-not $python -or $python.CommandType -ne 'Application') {
    throw 'Python 3 was not found as python3 or python.'
}

$requiredScopes = @(
    'Organization.Read.All',
    'User.Read.All',
    'Directory.Read.All',
    'RoleManagement.Read.Directory',
    'Policy.Read.All',
    'Policy.Read.ConditionalAccess',
    'DeviceManagementManagedDevices.Read.All',
    'DeviceManagementConfiguration.Read.All',
    'AuditLog.Read.All',
    'SecurityEvents.Read.All',
    'Group.Read.All',
    'Sites.Read.All'
)

$connectParameters = @{
    TenantId = $TenantId
    Scopes = $requiredScopes
    NoWelcome = $true
    ContextScope = 'Process'
}
if ($UseDeviceCode) {
    $connectParameters.UseDeviceCode = $true
}

$connectedByScript = $false
try {
    Connect-MgGraph @connectParameters
    $connectedByScript = $true
    $context = Get-MgContext
    Assert-DiscoveryTenantContext -TenantId $TenantId -Context $context

    $environment = Get-MgEnvironment -Name $context.Environment
    if (-not $environment -or -not $environment.GraphEndpoint) {
        throw "Could not determine the Microsoft Graph endpoint for '$($context.Environment)'."
    }
    $graphBaseUri = $environment.GraphEndpoint
    $target = "tenant $TenantId"
    if ($TenantKey) {
        $target += ", workspace $TenantKey"
    }
    if (-not $PSCmdlet.ShouldProcess($target, 'Collect discovery evidence and update tenant-local worksheets')) {
        return
    }

    try {
        $tenantSnapshot = Get-MfaCoverageSummary -TenantId $TenantId -GraphBaseUri $graphBaseUri
    }
    catch {
        $diagnostic = $_.Exception.Message
        Write-Warning "Aggregate identity snapshot unavailable; other discovery will continue. $diagnostic"
        $tenantSnapshot = [pscustomobject][ordered]@{
            SchemaVersion = 1
            Status = 'Unavailable'
            TenantId = $TenantId
            GeneratedAtUtc = [DateTimeOffset]::UtcNow.ToString('o')
            Population = 'Enabled member users'
            FailureReason = 'The aggregate identity snapshot could not be collected; see the runner warning.'
        }
    }

    $tenantDiscovery = Get-TenantDiscoverySnapshot -TenantId $TenantId -GraphBaseUri $graphBaseUri
    $tenantSnapshot | Add-Member -NotePropertyName Discovery -NotePropertyValue $tenantDiscovery
    if (
        $tenantDiscovery.Licensing.Status -eq 'Available' -and
        $tenantSnapshot.PSObject.Properties['AssignedSkuUserCounts']
    ) {
        $assignedSkuCounts = @{}
        foreach ($item in $tenantSnapshot.AssignedSkuUserCounts) {
            if ($item.SkuId) {
                $assignedSkuCounts[[string]$item.SkuId] = [int]$item.AssignedUserCount
            }
        }
        foreach ($license in $tenantDiscovery.Licensing.Items) {
            $assignedUserCount = $null
            if ($assignedSkuCounts.ContainsKey([string]$license.SkuId)) {
                $assignedUserCount = $assignedSkuCounts[[string]$license.SkuId]
            }
            $license | Add-Member `
                -NotePropertyName AssignedUserCount `
                -NotePropertyValue $assignedUserCount `
                -Force
        }
    }

    $tenant = $tenantDiscovery.Tenant
    if ($TenantKey) {
        $workspaceKey = $TenantKey
    }
    elseif ($tenant.Status -eq 'Available' -and $tenant.PrimaryDomain) {
        $workspaceKey = $tenant.PrimaryDomain
    }
    else {
        throw 'The primary domain could not be discovered. Supply -TenantKey with a stable tenant alias.'
    }
    $workspaceKey = ($workspaceKey -replace '[^a-zA-Z0-9.-]', '-').Trim('.-').ToLowerInvariant()
    if (-not $workspaceKey -or $workspaceKey -in @('.', '..')) {
        throw 'Tenant key must contain at least one letter or number.'
    }

    $tenantDiscoveryPath = Join-Path ([System.IO.Path]::GetFullPath($TenantRoot)) $workspaceKey
    $evidenceRoot = Join-Path $tenantDiscoveryPath 'Discovery\Evidence'
    $runName = Get-Date -Format 'yyyy-MM-dd_HHmmss'
    $runPath = Join-Path $evidenceRoot $runName
    if (Test-Path -LiteralPath $runPath) {
        throw "Discovery evidence folder already exists; run again after the timestamp changes: $runPath"
    }
    New-Item -ItemType Directory -Path $runPath -Force | Out-Null

    $tenantSnapshot.GeneratedAtUtc = [DateTimeOffset]::UtcNow.ToString('o')
    $snapshotPath = Join-Path $runPath 'tenant-snapshot.json'
    $tenantSnapshot | ConvertTo-Json -Depth 20 |
        Set-Content -LiteralPath $snapshotPath -Encoding utf8

    $policyStatus = 'Available'
    $policyErrors = [System.Collections.Generic.List[string]]::new()
    foreach ($export in @(
        @{
            Name = 'conditional-access-policies.json'
            Uri = "$graphBaseUri/v1.0/identity/conditionalAccess/policies"
            SingleObject = $false
        },
        @{
            Name = 'authentication-methods-policy.json'
            Uri = "$graphBaseUri/v1.0/policies/authenticationMethodsPolicy"
            SingleObject = $true
        },
        @{
            Name = 'intune-compliance-policies.json'
            Uri = "$graphBaseUri/v1.0/deviceManagement/deviceCompliancePolicies"
            SingleObject = $false
        },
        @{
            Name = 'intune-device-configurations.json'
            Uri = "$graphBaseUri/v1.0/deviceManagement/deviceConfigurations"
            SingleObject = $false
        },
        @{
            Name = 'secure-score-latest.json'
            Uri = "$graphBaseUri/v1.0/security/secureScores?`$top=1"
            SingleObject = $false
        },
        @{
            Name = 'secure-score-control-profiles.json'
            Uri = "$graphBaseUri/v1.0/security/secureScoreControlProfiles?`$top=999"
            SingleObject = $false
        },
        @{
            Name = 'sharepoint-root-site.json'
            Uri = "$graphBaseUri/v1.0/sites/root?`$select=id,name,displayName,webUrl,createdDateTime,lastModifiedDateTime"
            SingleObject = $true
        }
    )) {
        try {
            if ($export.SingleObject) {
                $records = Invoke-MgGraphRequest -Method GET -Uri $export.Uri
            }
            else {
                $records = @(Get-DiscoveryGraphCollection -Uri $export.Uri)
            }
            ConvertTo-Json -InputObject $records -Depth 20 |
                Set-Content -LiteralPath (Join-Path $runPath $export.Name) -Encoding utf8
        }
        catch {
            $policyStatus = 'Partially available'
            $policyErrors.Add("$($export.Name): $($_.Exception.Message)")
            Write-Warning "Policy/config export '$($export.Name)' failed: $($_.Exception.Message)"
        }
    }

    $detailedStatus = 'Not requested'
    $detailedErrors = [System.Collections.Generic.List[string]]::new()
    if ($IncludeDetailedData) {
        $detailedStatus = 'Available'
        foreach ($export in @(
            @{
                Name = 'users-detailed.json'
                Uri = "$graphBaseUri/v1.0/users?`$select=id,displayName,userPrincipalName,userType,accountEnabled&`$top=999"
                SingleObject = $false
            },
            @{
                Name = 'managed-devices-detailed.json'
                Uri = "$graphBaseUri/v1.0/deviceManagement/managedDevices?`$select=id,deviceName,operatingSystem,complianceState,userPrincipalName&`$top=999"
                SingleObject = $false
            },
            @{
                Name = 'authentication-registration-detailed.json'
                Uri = "$graphBaseUri/v1.0/reports/authenticationMethods/userRegistrationDetails?`$top=999"
                SingleObject = $false
            },
            @{
                Name = 'microsoft-365-groups-detailed.json'
                Uri = "$graphBaseUri/v1.0/groups?`$select=id,displayName,groupTypes,visibility,resourceProvisioningOptions,createdDateTime&`$top=999"
                SingleObject = $false
            },
            @{
                Name = 'directory-role-members-detailed.json'
                Uri = "$graphBaseUri/v1.0/roleManagement/directory/roleAssignments?`$select=roleDefinitionId,principalId&`$expand=principal&`$top=999"
                SingleObject = $false
            }
        )) {
            try {
                if ($export.SingleObject) {
                    $records = Invoke-MgGraphRequest -Method GET -Uri $export.Uri
                }
                else {
                    $records = @(Get-DiscoveryGraphCollection -Uri $export.Uri)
                }
                ConvertTo-Json -InputObject $records -Depth 20 |
                    Set-Content -LiteralPath (Join-Path $runPath $export.Name) -Encoding utf8
            }
            catch {
                $detailedStatus = 'Partially available'
                $detailedErrors.Add("$($export.Name): $($_.Exception.Message)")
                Write-Warning "Optional detailed export '$($export.Name)' failed: $($_.Exception.Message)"
            }
        }
    }

    $manifest = [ordered]@{
        SchemaVersion = 1
        TenantId = $TenantId
        TenantKey = $workspaceKey
        Organization = $tenant.DisplayName
        CollectedAtUtc = $tenantSnapshot.GeneratedAtUtc
        GraphEnvironment = $context.Environment
        AuthenticationType = $context.AuthType
        Scopes = @($context.Scopes)
        IncludeDetailedData = [bool]$IncludeDetailedData
        PolicyExportsStatus = $policyStatus
        PolicyExportErrors = @($policyErrors)
        DetailedExportsStatus = $detailedStatus
        DetailedExportErrors = @($detailedErrors)
        Discovery = $tenantDiscovery
    }
    $manifest | ConvertTo-Json -Depth 20 |
        Set-Content -LiteralPath (Join-Path $runPath 'collection-manifest.json') -Encoding utf8

    $relativeEvidenceLink = "Evidence/$runName/collection-summary.md"
    $importArguments = @(
        $importer,
        $snapshotPath,
        '--tenant-key',
        $workspaceKey,
        '--evidence-link',
        $relativeEvidenceLink,
        '--tenant-root',
        [System.IO.Path]::GetFullPath($TenantRoot),
        '--project-root',
        $repositoryRoot
    )
    & $python.Source @importArguments
    if ($LASTEXITCODE -ne 0) {
        throw "Discovery importer failed with exit code $LASTEXITCODE. Evidence remains in $runPath."
    }

    Write-Host "Discovery evidence saved to: $runPath"
}
finally {
    if ($connectedByScript) {
        Disconnect-MgGraph | Out-Null
    }
}
