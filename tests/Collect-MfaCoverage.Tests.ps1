$ErrorActionPreference = 'Stop'
$script:FailRegistrationRequest = $false
$script:FailDeviceRequest = $false
$script:FailConditionalAccessRequest = $false

. (Join-Path $PSScriptRoot '../Tools/Maester/Collect-MfaCoverage.ps1')

function Invoke-MgGraphRequest {
    param(
        [string]$Method,
        [string]$Uri
    )

    if ($Uri.Contains('/users?page=2')) {
        return @{ value = @(
            @{ id = 'u3'; userType = 'Member'; accountEnabled = $true; assignedLicenses = @(@{ skuId = 'sku-1' }) },
            @{ id = 'u4'; userType = 'Member'; accountEnabled = $true; assignedLicenses = @() },
            @{ id = 'disabled'; userType = 'Member'; accountEnabled = $false; assignedLicenses = @(@{ skuId = 'sku-1' }) }
        ) }
    }
    if ($Uri.Contains('/users?')) {
        if (-not $Uri.Contains('assignedLicenses')) {
            throw 'The enabled user inventory must request assignedLicenses.'
        }
        return @{ value = @(
            @{ id = 'u1'; userType = 'Member'; accountEnabled = $true; assignedLicenses = @(@{ skuId = 'sku-1' }) },
            @{ id = 'u2'; userType = 'Member'; accountEnabled = $true; assignedLicenses = @() },
            @{ id = 'guest'; userType = 'Guest'; accountEnabled = $true }
        ); '@odata.nextLink' = 'https://graph.microsoft.com/v1.0/users?page=2' }
    }
    if ($Uri.Contains('/userRegistrationDetails')) {
        if ($script:FailRegistrationRequest) {
            throw 'Forbidden: non-premium tenant'
        }
        return @{ value = @(
            @{ id = 'u1'; isMfaRegistered = $true; isMfaCapable = $true },
            @{ id = 'u2'; isMfaRegistered = $false; isMfaCapable = $false },
            @{ id = 'u3'; isMfaRegistered = $true; isMfaCapable = $false },
            @{ id = 'guest'; isMfaRegistered = $true; isMfaCapable = $true }
        ) }
    }
    if ($Uri.Contains('/conditionalAccess/policies')) {
        if ($script:FailConditionalAccessRequest) {
            throw 'Forbidden: Conditional Access permission missing'
        }
        return @{ value = @(
            @{
                state = 'enabled'
                displayName = 'Group policy'
                grantControls = @{ builtInControls = @('mfa'); operator = 'OR' }
                conditions = @{ users = @{ includeGroups = @('g1'); excludeUsers = @('u2') } }
            },
            @{
                state = 'enabled'
                displayName = 'Role policy'
                grantControls = @{ builtInControls = @('mfa'); operator = 'OR' }
                conditions = @{ users = @{ includeRoles = @('r1') } }
            },
            @{
                state = 'enabled'
                displayName = 'All users except group policy'
                grantControls = @{ builtInControls = @('mfa'); operator = 'OR' }
                conditions = @{ users = @{ includeUsers = @('All'); excludeGroups = @('g1') } }
            },
            @{
                state = 'enabled'
                displayName = 'OR policy'
                grantControls = @{
                    builtInControls = @('mfa', 'compliantDevice')
                    operator = 'OR'
                }
                conditions = @{ users = @{ includeUsers = @('All') } }
            },
            @{
                state = 'enabled'
                displayName = 'Authentication strength policy'
                grantControls = @{
                    builtInControls = @()
                    operator = 'AND'
                    authenticationStrength = @{ id = 'strength-id' }
                }
                conditions = @{ users = @{ includeUsers = @('All') } }
            },
            @{
                state = 'disabled'
                displayName = 'Disabled policy'
                grantControls = @{ builtInControls = @('mfa'); operator = 'OR' }
                conditions = @{ users = @{ includeUsers = @('All') } }
            }
        ) }
    }
    if ($Uri.Contains('/domains?')) {
        return @{ value = @(
            @{ id = 'example.com'; isVerified = $true; isDefault = $true },
            @{ id = 'example.onmicrosoft.com'; isVerified = $true; isDefault = $false },
            @{ id = 'unverified.example'; isVerified = $false; isDefault = $false }
        ) }
    }
    if ($Uri.Contains('/deviceManagement/managedDevices')) {
        if ($script:FailDeviceRequest) {
            throw 'Forbidden: Intune permission missing'
        }
        return @{ value = @(
            @{ operatingSystem = 'Windows'; complianceState = 'compliant'; isEncrypted = $true },
            @{ operatingSystem = 'Windows'; complianceState = 'noncompliant'; isEncrypted = $false },
            @{ operatingSystem = 'Windows'; complianceState = 'unknown'; isEncrypted = $null },
            @{ operatingSystem = 'iOS'; complianceState = 'unknown'; isEncrypted = $true }
        ) }
    }
    if ($Uri.Contains('/security/secureScores')) {
        return @{ value = @(
            @{ currentScore = 62; maxScore = 100; createdDateTime = '2026-12-14T20:00:00Z' }
        ) }
    }
    if ($Uri.Contains('/groups?')) {
        return @{ value = @(
            @{ id = 'team1'; resourceProvisioningOptions = @('Team') },
            @{ id = 'group1'; resourceProvisioningOptions = @() },
            @{ id = 'team2'; resourceProvisioningOptions = @('Team') }
        ) }
    }
    if ($Uri.Contains('/groups/g1/transitiveMembers/')) {
        return @{ value = @(
            @{ id = 'u1' },
            @{ id = 'u2' },
            @{ id = 'u3' }
        ) }
    }
    if ($Uri.Contains('/roleAssignments?')) {
        return @{ value = @(
            @{ principalId = 'u4'; principalType = 'User' }
        ) }
    }
    throw "Unexpected mocked Microsoft Graph URI: $Uri"
}

$summary = Get-MfaCoverageSummary `
    -TenantId 'tenant-id' `
    -GraphBaseUri 'https://graph.microsoft.com'

$expected = @{
    UserCount = 6
    EnabledMemberCount = 4
    LicensedUserCount = 3
    UnlicensedUserCount = 3
    MfaRegisteredCount = 2
    MfaCapableCount = 1
    MfaUnregisteredCount = 1
    RegistrationDetailsUnavailableCount = 1
    EnabledMfaPolicyCount = 3
    MfaPolicyTargetedMemberCount = 3
    MfaPolicyNotTargetedMemberCount = 1
    EnabledAuthenticationStrengthPolicyCountNotCounted = 1
    EnabledGuestCount = 1
    DisabledAccountCount = 1
    'Domains:VerifiedDomainCount' = 2
    'Domains:DefaultDomainCount' = 1
    'ManagedDevices:DeviceRecordCount' = 4
    'ManagedDevices:WindowsDeviceRecordCount' = 3
    'ManagedDevices:CompliantDeviceCount' = 1
    'ManagedDevices:NoncompliantDeviceCount' = 1
    'ManagedDevices:OtherComplianceStateDeviceCount' = 2
    'ManagedDevices:EncryptedDeviceCount' = 2
    'ManagedDevices:UnencryptedDeviceCount' = 1
    'ManagedDevices:EncryptionStateUnavailableDeviceCount' = 1
    'SecureScore:CurrentScore' = 62
    'SecureScore:MaximumScore' = 100
    'Teams:TeamCount' = 2
}
foreach ($name in $expected.Keys) {
    if ($name.Contains(':')) {
        $section, $property = $name.Split(':', 2)
        $actual = $summary.$section.$property
    }
    else {
        $actual = $summary.$name
    }
    if ($actual -ne $expected[$name]) {
        throw "Expected $name to be $($expected[$name]); got $actual."
    }
}
if ($summary.UserTypeStatusCounts.Count -ne 3) {
    throw 'User summary should contain only aggregated type and account status counts.'
}
$assignedSkuCount = @(
    $summary.AssignedSkuUserCounts | Where-Object { $_.SkuId -eq 'sku-1' }
)
if ($assignedSkuCount.Count -ne 1 -or $assignedSkuCount[0].AssignedUserCount -ne 3) {
    throw 'Per-SKU assignment output should contain counts only, not user records.'
}
$windowsCompliance = @(
    $summary.ManagedDevices.OperatingSystemComplianceCounts |
        Where-Object { $_.OperatingSystem -eq 'Windows' }
)
if (
    ($windowsCompliance | Where-Object { $_.ComplianceState -eq 'compliant' }).Count -ne 1 -or
    ($windowsCompliance | Where-Object { $_.ComplianceState -eq 'noncompliant' }).Count -ne 1 -or
    ($windowsCompliance | Where-Object { $_.ComplianceState -eq 'unknown' }).Count -ne 1
) {
    throw 'Device summary should group compliance state by operating system.'
}
$osCounts = @{}
foreach ($item in $summary.ManagedDevices.OperatingSystemCounts) {
    $osCounts[$item.OperatingSystem] = $item.Count
}
if ($osCounts.Windows -ne 3 -or $osCounts.iOS -ne 1) {
    throw 'Managed-device inventory should include aggregate counts for each operating system.'
}

$script:FailRegistrationRequest = $true
$unlicensedSummary = Get-MfaCoverageSummary `
    -TenantId 'tenant-id' `
    -GraphBaseUri 'https://graph.microsoft.com'
if (
    $unlicensedSummary.RegistrationDetailsStatus -ne 'Unavailable' -or
    $null -ne $unlicensedSummary.MfaRegisteredCount -or
    $unlicensedSummary.RegistrationDetailsUnavailableCount -ne 4 -or
    $unlicensedSummary.MfaPolicyTargetedMemberCount -ne 3 -or
    $unlicensedSummary.MfaPolicyNotTargetedMemberCount -ne 1
) {
    throw 'Registration API failure should leave policy-targeting results available.'
}

$script:FailConditionalAccessRequest = $true
$conditionalAccessUnavailable = Get-MfaCoverageSummary `
    -TenantId 'tenant-id' `
    -GraphBaseUri 'https://graph.microsoft.com'
if (
    $conditionalAccessUnavailable.ConditionalAccess.Status -ne 'Unavailable' -or
    $null -ne $conditionalAccessUnavailable.ConditionalAccess.EnabledPolicyCount -or
    $conditionalAccessUnavailable.UserCount -ne 6 -or
    $conditionalAccessUnavailable.ManagedDevices.DeviceRecordCount -ne 4
) {
    throw 'Conditional Access failure should not discard other aggregate tenant data.'
}
$script:FailConditionalAccessRequest = $false

$script:FailDeviceRequest = $true
$partialSummary = Get-MfaCoverageSummary `
    -TenantId 'tenant-id' `
    -GraphBaseUri 'https://graph.microsoft.com'
if (
    $partialSummary.ManagedDevices.Status -ne 'Unavailable' -or
    $partialSummary.SecureScore.CurrentScore -ne 62 -or
    $partialSummary.Teams.TeamCount -ne 2
) {
    throw 'An unavailable Intune source should not discard other tenant snapshot sections.'
}

Write-Output 'MFA coverage collector mock tests passed.'
