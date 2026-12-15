$ErrorActionPreference = 'Stop'
$script:FailSharePointRequest = $false

. (Join-Path $PSScriptRoot '../Tools/Maester/Collect-Discovery.ps1')

function Invoke-MgGraphRequest {
    param(
        [string]$Method,
        [string]$Uri
    )

    if ($Uri.Contains('/organization?')) {
        return @{ value = @(
            @{
                id = 'tenant-id'
                displayName = 'Example Directory'
                verifiedDomains = @(
                    @{ name = 'example.com'; isVerified = $true; isDefault = $true },
                    @{ name = 'example.onmicrosoft.com'; isVerified = $true; isDefault = $false }
                )
            }
        ) }
    }
    if ($Uri.Contains('/subscribedSkus?')) {
        if (-not $Uri.Contains('$select=skuId,skuPartNumber')) {
            throw 'License inventory should select the SKU identifier for aggregate assignment matching.'
        }
        return @{ value = @(
            @{
                skuId = 'sku-business-premium'
                skuPartNumber = 'O365_BUSINESS_PREMIUM'
                consumedUnits = 12
                prepaidUnits = @{ enabled = 15; suspended = 1 }
                capabilityStatus = 'Enabled'
            },
            @{
                skuId = 'sku-e3'
                skuPartNumber = 'SPE_E3'
                consumedUnits = 5
                prepaidUnits = @{ enabled = 5 }
                capabilityStatus = 'Enabled'
            }
        ) }
    }
    if ($Uri.Contains('/roleDefinitions')) {
        if ($Uri.Contains('?')) {
            throw 'Role definitions request should not use unsupported query options.'
        }
        return @{ value = @(
            @{ id = 'role1'; displayName = 'Global Administrator' },
            @{ id = 'role2'; displayName = 'User Administrator' }
        ) }
    }
    if ($Uri.Contains('/roleAssignments?')) {
        if (
            -not $Uri.Contains('$select=roleDefinitionId,principalId') -or
            -not $Uri.Contains('$expand=principal')
        ) {
            throw 'Role assignments should select valid fields and expand the principal.'
        }
        return @{ value = @(
            @{ roleDefinitionId = 'role1'; principalId = 'u1'; principal = @{ '@odata.type' = '#microsoft.graph.user' } },
            @{ roleDefinitionId = 'role1'; principalId = 'g1'; principal = @{ '@odata.type' = '#microsoft.graph.group' } },
            @{ roleDefinitionId = 'role2'; principalId = 'u2'; principal = @{ '@odata.type' = '#microsoft.graph.user' } },
            @{ roleDefinitionId = 'role1'; principalId = 'sp1'; principal = @{ '@odata.type' = '#microsoft.graph.servicePrincipal' } },
            @{ roleDefinitionId = 'missing'; principalId = 'u3'; principal = @{ '@odata.type' = '#microsoft.graph.user' } }
        ) }
    }
    if ($Uri.Contains('/deviceCompliancePolicies?')) {
        return @{ value = @(@{ id = 'policy1' }, @{ id = 'policy2' }) }
    }
    if ($Uri.Contains('/deviceConfigurations?')) {
        return @{ value = @(@{ id = 'configuration1' }) }
    }
    if ($Uri.Contains('/groups?')) {
        return @{ value = @(
            @{ resourceProvisioningOptions = @('Team'); visibility = 'Public' },
            @{ resourceProvisioningOptions = @('Team'); visibility = 'Private' },
            @{ resourceProvisioningOptions = @('Team'); visibility = 'HiddenMembership' },
            @{ resourceProvisioningOptions = @(); visibility = 'Public' }
        ) }
    }
    if ($Uri.Contains('/sites/getAllSites')) {
        if ($script:FailSharePointRequest) {
            throw 'Forbidden: Sites.Read.All consent missing'
        }
        return @{ value = @(
            @{ id = 'site1'; isPersonalSite = $false },
            @{ id = 'site2'; isPersonalSite = $true }
        ) }
    }
    throw "Unexpected mocked Microsoft Graph URI: $Uri"
}

$snapshot = Get-TenantDiscoverySnapshot `
    -TenantId 'tenant-id' `
    -GraphBaseUri 'https://graph.microsoft.com'

if (
    $snapshot.Tenant.Status -ne 'Available' -or
    $snapshot.Tenant.DisplayName -ne 'Example Directory' -or
    $snapshot.Tenant.PrimaryDomain -ne 'example.com' -or
    $snapshot.Tenant.DefaultDomain -ne 'example.com' -or
    $snapshot.Tenant.VerifiedDomains.Count -ne 2 -or
    $snapshot.Tenant.DomainDetails.Count -ne 2 -or
    $snapshot.Tenant.DomainDetails[0].IsVerified -ne $true
) {
    throw 'Organization discovery should return aggregate tenant details.'
}

Assert-DiscoveryTenantContext `
    -TenantId 'tenant-id' `
    -Context ([pscustomobject]@{ TenantId = 'tenant-id' })
$tenantMismatchDetected = $false
try {
    Assert-DiscoveryTenantContext `
        -TenantId 'tenant-id' `
        -Context ([pscustomobject]@{ TenantId = 'different-tenant' })
}
catch {
    $tenantMismatchDetected = $_.Exception.Message -match 'Unexpected tenant selected'
}
if (-not $tenantMismatchDetected) {
    throw 'The standalone collector should reject a connected tenant that does not match the requested tenant.'
}
if (
    $snapshot.Licensing.Status -ne 'Available' -or
    $snapshot.Licensing.Items.Count -ne 2 -or
    $snapshot.Licensing.Items[0].Assigned -ne 12 -or
    $snapshot.Licensing.Items[0].Available -ne 3 -or
    $snapshot.Licensing.Items[0].SkuId -ne 'sku-business-premium' -or
    $snapshot.Licensing.Items[0].EnabledUnits -ne 15 -or
    $snapshot.Licensing.Items[0].SuspendedUnits -ne 1
) {
    throw 'License discovery should return assigned and available SKU quantities.'
}
if (
    $snapshot.DirectoryRoles.Status -ne 'Available' -or
    $snapshot.DirectoryRoles.Items.Count -ne 2 -or
    $snapshot.DirectoryRoles.Items[0].UserAssignments -ne 1 -or
    $snapshot.DirectoryRoles.Items[0].GroupAssignments -ne 1
) {
    throw 'Directory role discovery should count user and group assignments.'
}
if (
    $snapshot.Intune.Status -ne 'Available' -or
    $snapshot.Intune.CompliancePolicyCount -ne 2 -or
    $snapshot.Intune.DeviceConfigurationProfileCount -ne 1
) {
    throw 'Intune discovery should return policy inventory counts.'
}
if (
    $snapshot.Teams.Status -ne 'Available' -or
    $snapshot.Teams.TeamCount -ne 3 -or
    $snapshot.Teams.PublicTeamCount -ne 1 -or
    $snapshot.Teams.PrivateTeamCount -ne 1 -or
    $snapshot.Teams.OtherVisibilityTeamCount -ne 1
) {
    throw 'Teams discovery should classify visibility without exposing group identifiers.'
}
if (
    $snapshot.SharePoint.Status -ne 'Available' -or
    $snapshot.SharePoint.TotalSiteCount -ne 2 -or
    $snapshot.SharePoint.SiteCount -ne 1 -or
    $snapshot.SharePoint.OneDriveSiteCount -ne 1
) {
    throw 'SharePoint discovery should distinguish SharePoint and OneDrive site totals.'
}

$script:FailSharePointRequest = $true
$partialSnapshot = Get-TenantDiscoverySnapshot `
    -TenantId 'tenant-id' `
    -GraphBaseUri 'https://graph.microsoft.com'
if (
    $partialSnapshot.SharePoint.Status -ne 'Unavailable' -or
    $partialSnapshot.SharePoint.FailureReason -notmatch 'Sites.Read.All'
) {
    throw 'A failed SharePoint source should be marked unavailable independently.'
}

Write-Output 'Tenant discovery collector mock tests passed.'
