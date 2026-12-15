function Get-MfaGraphProperty {
    param(
        [AllowNull()]
        [object]$InputObject,
        [Parameter(Mandatory)]
        [string]$Name
    )

    if ($null -eq $InputObject) {
        return $null
    }
    if ($InputObject -is [System.Collections.IDictionary]) {
        return $InputObject[$Name]
    }
    $property = $InputObject.PSObject.Properties[$Name]
    if ($property) {
        return $property.Value
    }
    return $null
}

function Get-MfaGraphCollection {
    param(
        [Parameter(Mandatory)]
        [string]$Uri
    )

    $items = [System.Collections.Generic.List[object]]::new()
    while ($Uri) {
        try {
            $response = Invoke-MgGraphRequest -Method GET -Uri $Uri
        }
        catch {
            throw "Microsoft Graph read failed for '$Uri': $($_.Exception.Message)"
        }
        foreach ($item in @(Get-MfaGraphProperty -InputObject $response -Name 'value')) {
            if ($null -ne $item) {
                $items.Add($item)
            }
        }
        $Uri = [string](Get-MfaGraphProperty -InputObject $response -Name '@odata.nextLink')
    }
    return ,$items.ToArray()
}

function Get-MfaGroupMemberIds {
    param(
        [Parameter(Mandatory)]
        [string]$GraphBaseUri,
        [Parameter(Mandatory)]
        [string]$GroupId,
        [Parameter(Mandatory)]
        [hashtable]$GroupCache
    )

    if (-not $GroupCache.ContainsKey($GroupId)) {
        $uri = "$GraphBaseUri/v1.0/groups/$GroupId/transitiveMembers/microsoft.graph.user?`$select=id&`$top=999"
        $members = Get-MfaGraphCollection -Uri $uri
        $GroupCache[$GroupId] = @(
            foreach ($member in $members) {
                [string](Get-MfaGraphProperty -InputObject $member -Name 'id')
            }
        )
    }
    return ,$GroupCache[$GroupId]
}

function Get-MfaRoleMemberIds {
    param(
        [Parameter(Mandatory)]
        [string]$GraphBaseUri,
        [Parameter(Mandatory)]
        [string]$RoleId,
        [Parameter(Mandatory)]
        [hashtable]$GroupCache,
        [Parameter(Mandatory)]
        [hashtable]$RoleCache
    )

    if (-not $RoleCache.ContainsKey($RoleId)) {
        $filter = [uri]::EscapeDataString("roleDefinitionId eq '$RoleId'")
        $uri = "$GraphBaseUri/v1.0/roleManagement/directory/roleAssignments?`$filter=$filter&`$select=principalId,principalType&`$top=999"
        $members = [System.Collections.Generic.HashSet[string]]::new(
            [System.StringComparer]::OrdinalIgnoreCase
        )
        foreach ($assignment in (Get-MfaGraphCollection -Uri $uri)) {
            $principalId = [string](Get-MfaGraphProperty -InputObject $assignment -Name 'principalId')
            $principalType = [string](Get-MfaGraphProperty -InputObject $assignment -Name 'principalType')
            if ($principalType -eq 'User' -and $principalId) {
                $members.Add($principalId) | Out-Null
            }
            elseif ($principalType -eq 'Group' -and $principalId) {
                foreach ($userId in (Get-MfaGroupMemberIds -GraphBaseUri $GraphBaseUri -GroupId $principalId -GroupCache $GroupCache)) {
                    $members.Add($userId) | Out-Null
                }
            }
        }
        $RoleCache[$RoleId] = @($members)
    }
    return ,$RoleCache[$RoleId]
}

function Get-MfaPolicyUserSet {
    param(
        [Parameter(Mandatory)]
        [object]$UserConditions,
        [Parameter(Mandatory)]
        [string]$Selection,
        [Parameter(Mandatory)]
        [string]$GraphBaseUri,
        [Parameter(Mandatory)]
        [System.Collections.Generic.HashSet[string]]$EnabledMemberIds,
        [Parameter(Mandatory)]
        [hashtable]$GroupCache,
        [Parameter(Mandatory)]
        [hashtable]$RoleCache
    )

    $users = [System.Collections.Generic.HashSet[string]]::new(
        [System.StringComparer]::OrdinalIgnoreCase
    )
    $userIds = @(
        Get-MfaGraphProperty -InputObject $UserConditions -Name "${Selection}Users" |
            Where-Object { $null -ne $_ -and [string]$_ }
    )
    if ($Selection -eq 'include' -and $userIds -contains 'All') {
        $users.UnionWith($EnabledMemberIds)
    }
    foreach ($userId in $userIds) {
        if ($EnabledMemberIds.Contains([string]$userId)) {
            $users.Add([string]$userId) | Out-Null
        }
    }

    foreach (
        $groupId in @(
            Get-MfaGraphProperty -InputObject $UserConditions -Name "${Selection}Groups" |
                Where-Object { $null -ne $_ -and [string]$_ }
        )
    ) {
        foreach ($userId in (Get-MfaGroupMemberIds -GraphBaseUri $GraphBaseUri -GroupId ([string]$groupId) -GroupCache $GroupCache)) {
            if ($EnabledMemberIds.Contains($userId)) {
                $users.Add($userId) | Out-Null
            }
        }
    }

    foreach (
        $roleId in @(
            Get-MfaGraphProperty -InputObject $UserConditions -Name "${Selection}Roles" |
                Where-Object { $null -ne $_ -and [string]$_ }
        )
    ) {
        foreach ($userId in (Get-MfaRoleMemberIds -GraphBaseUri $GraphBaseUri -RoleId ([string]$roleId) -GroupCache $GroupCache -RoleCache $RoleCache)) {
            if ($EnabledMemberIds.Contains($userId)) {
                $users.Add($userId) | Out-Null
            }
        }
    }
    return ,$users
}

function Get-MfaCoverageSummary {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string]$TenantId,
        [Parameter(Mandatory)]
        [string]$GraphBaseUri
    )

    $GraphBaseUri = $GraphBaseUri.TrimEnd('/')
    $users = Get-MfaGraphCollection -Uri "$GraphBaseUri/v1.0/users?`$select=id,userType,accountEnabled,assignedLicenses&`$top=999"
    $enabledMemberIds = [System.Collections.Generic.HashSet[string]]::new(
        [System.StringComparer]::OrdinalIgnoreCase
    )
    $enabledGuestCount = 0
    $disabledAccountCount = 0
    $licensedUserCount = 0
    $unlicensedUserCount = 0
    $assignedSkuUserCounts = @{}
    $userTypeStatusCounts = @{}
    foreach ($user in $users) {
        $userType = Get-MfaGraphProperty -InputObject $user -Name 'userType'
        $accountEnabled = Get-MfaGraphProperty -InputObject $user -Name 'accountEnabled'
        if (-not $userType) {
            $userType = 'Unspecified'
        }
        $accountEnabledLabel = switch ($accountEnabled) {
            $true { 'Yes' }
            $false { 'No' }
            default { 'Unknown' }
        }
        $userGroupKey = "$userType|$accountEnabledLabel"
        if (-not $userTypeStatusCounts.ContainsKey($userGroupKey)) {
            $userTypeStatusCounts[$userGroupKey] = 0
        }
        $userTypeStatusCounts[$userGroupKey]++
        $assignedLicenses = @(
            Get-MfaGraphProperty -InputObject $user -Name 'assignedLicenses' |
                Where-Object { $null -ne $_ }
        )
        if ($assignedLicenses.Count -gt 0) {
            $licensedUserCount++
            foreach ($license in $assignedLicenses) {
                $skuId = [string](Get-MfaGraphProperty -InputObject $license -Name 'skuId')
                if ($skuId) {
                    if (-not $assignedSkuUserCounts.ContainsKey($skuId)) {
                        $assignedSkuUserCounts[$skuId] = 0
                    }
                    $assignedSkuUserCounts[$skuId]++
                }
            }
        }
        else {
            $unlicensedUserCount++
        }
        if ($accountEnabled -eq $false) {
            $disabledAccountCount++
        }
        elseif ($accountEnabled -eq $true) {
            if ($userType -eq 'Guest') {
                $enabledGuestCount++
            }
            elseif ($userType -eq 'Member') {
                $userId = [string](Get-MfaGraphProperty -InputObject $user -Name 'id')
                if ($userId) {
                    $enabledMemberIds.Add($userId) | Out-Null
                }
            }
        }
    }
    $userTypeStatusSummary = @(
        foreach ($groupKey in $userTypeStatusCounts.Keys | Sort-Object) {
            $groupValues = $groupKey.Split('|', 2)
            [pscustomobject][ordered]@{
                UserType = $groupValues[0]
                AccountEnabled = $groupValues[1]
                Count = $userTypeStatusCounts[$groupKey]
            }
        }
    )
    $assignedSkuSummary = @(
        foreach ($skuId in $assignedSkuUserCounts.Keys | Sort-Object) {
            [pscustomobject][ordered]@{
                SkuId = $skuId
                AssignedUserCount = $assignedSkuUserCounts[$skuId]
            }
        }
    )

    $domainSnapshot = [pscustomobject][ordered]@{
        Status = 'Available'
        VerifiedDomainCount = 0
        DefaultDomainCount = 0
        FailureReason = $null
    }
    try {
        $domains = Get-MfaGraphCollection -Uri "$GraphBaseUri/v1.0/domains?`$select=id,isVerified,isDefault&`$top=999"
        $domainSnapshot.VerifiedDomainCount = @(
            $domains | Where-Object {
                (Get-MfaGraphProperty -InputObject $_ -Name 'isVerified') -eq $true
            }
        ).Count
        $domainSnapshot.DefaultDomainCount = @(
            $domains | Where-Object {
                (Get-MfaGraphProperty -InputObject $_ -Name 'isDefault') -eq $true
            }
        ).Count
    }
    catch {
        $domainSnapshot.Status = 'Unavailable'
        $domainSnapshot.FailureReason = 'Microsoft Graph could not return domain verification details.'
        Write-Warning $domainSnapshot.FailureReason
    }

    $registrationDetailsStatus = 'Available'
    $registrationDetailsFailureReason = $null
    $registeredCount = $null
    $capableCount = $null
    $unregisteredCount = $null
    $registrationDetailsUnavailableCount = $enabledMemberIds.Count
    try {
        $registrationDetails = Get-MfaGraphCollection -Uri "$GraphBaseUri/v1.0/reports/authenticationMethods/userRegistrationDetails"
    }
    catch {
        $registrationDetailsStatus = 'Unavailable'
        if ($_.Exception.Message -match '(?i)\b(403|Forbidden|NonPremiumTenant)\b') {
            $registrationDetailsFailureReason = (
                'Microsoft Entra MFA registration reporting is unavailable for this tenant. ' +
                    'The endpoint requires an Entra ID P1 or P2 license, AuditLog.Read.All ' +
                    'consent, and a supported Entra role.'
            )
        }
        else {
            $registrationDetailsFailureReason = (
                'Microsoft Graph could not return MFA registration details. ' +
                    'Check Graph permissions and retry.'
            )
        }
        Write-Warning (
            "MFA registration details unavailable: $registrationDetailsFailureReason " +
                'Continuing with Conditional Access policy targeting.'
        )
    }

    if ($registrationDetailsStatus -eq 'Available') {
        $registrationByUser = @{}
        foreach ($detail in $registrationDetails) {
            $userId = [string](Get-MfaGraphProperty -InputObject $detail -Name 'id')
            if ($userId -and $enabledMemberIds.Contains($userId)) {
                $registrationByUser[$userId] = $detail
            }
        }

        $registeredCount = 0
        $capableCount = 0
        $unregisteredCount = 0
        foreach ($userId in $enabledMemberIds) {
            $detail = $registrationByUser[$userId]
            if ($null -eq $detail) {
                continue
            }
            if ((Get-MfaGraphProperty -InputObject $detail -Name 'isMfaRegistered') -eq $true) {
                $registeredCount++
            }
            elseif ((Get-MfaGraphProperty -InputObject $detail -Name 'isMfaRegistered') -eq $false) {
                $unregisteredCount++
            }
            if ((Get-MfaGraphProperty -InputObject $detail -Name 'isMfaCapable') -eq $true) {
                $capableCount++
            }
        }
        $registrationDetailsUnavailableCount = $enabledMemberIds.Count - $registeredCount - $unregisteredCount
    }

    $groupCache = @{}
    $roleCache = @{}
    $policyTargetedIds = [System.Collections.Generic.HashSet[string]]::new(
        [System.StringComparer]::OrdinalIgnoreCase
    )
    $enabledMfaPolicyCount = 0
    $authenticationStrengthPolicyCount = 0
    $enabledConditionalAccessPolicyCount = 0
    $reportOnlyConditionalAccessPolicyCount = 0
    $disabledConditionalAccessPolicyCount = 0
    $conditionalAccessStatus = 'Available'
    $conditionalAccessFailureReason = $null
    try {
        $policies = Get-MfaGraphCollection -Uri "$GraphBaseUri/v1.0/identity/conditionalAccess/policies?`$top=999"
        foreach ($policy in $policies) {
        $policyState = Get-MfaGraphProperty -InputObject $policy -Name 'state'
        if ($policyState -eq 'enabled') {
            $enabledConditionalAccessPolicyCount++
        }
        elseif ($policyState -eq 'enabledForReportingButNotEnforced') {
            $reportOnlyConditionalAccessPolicyCount++
        }
        elseif ($policyState -eq 'disabled') {
            $disabledConditionalAccessPolicyCount++
        }
        if ($policyState -ne 'enabled') {
            continue
        }
        $grantControls = Get-MfaGraphProperty -InputObject $policy -Name 'grantControls'
        if ($null -eq $grantControls) {
            continue
        }
        $builtInControls = @(
            Get-MfaGraphProperty -InputObject $grantControls -Name 'builtInControls'
        )
        $authenticationStrength = Get-MfaGraphProperty -InputObject $grantControls -Name 'authenticationStrength'
        if ($builtInControls -notcontains 'mfa') {
            if ($authenticationStrength) {
                $authenticationStrengthPolicyCount++
            }
            continue
        }
        $otherGrantCount = 0
        foreach ($grantName in @('customAuthenticationFactors', 'termsOfUse')) {
            $otherGrantCount += @(
                Get-MfaGraphProperty -InputObject $grantControls -Name $grantName |
                    Where-Object { $null -ne $_ }
            ).Count
        }
        if ($authenticationStrength) {
            $otherGrantCount++
        }
        $builtInControls = @($builtInControls | Where-Object { $_ })
        $allGrantCount = $builtInControls.Count + $otherGrantCount
        $operator = [string](Get-MfaGraphProperty -InputObject $grantControls -Name 'operator')
        if ($allGrantCount -gt 1 -and $operator -ne 'AND') {
            if ($authenticationStrength) {
                $authenticationStrengthPolicyCount++
            }
            continue
        }
        $enabledMfaPolicyCount++

        $conditions = Get-MfaGraphProperty -InputObject $policy -Name 'conditions'
        $userConditions = Get-MfaGraphProperty -InputObject $conditions -Name 'users'
        if ($null -eq $userConditions) {
            throw "Enabled MFA policy '$((Get-MfaGraphProperty -InputObject $policy -Name 'displayName'))' has no readable user conditions."
        }
        $included = Get-MfaPolicyUserSet -UserConditions $userConditions -Selection 'include' -GraphBaseUri $GraphBaseUri -EnabledMemberIds $enabledMemberIds -GroupCache $groupCache -RoleCache $roleCache
        $excluded = Get-MfaPolicyUserSet -UserConditions $userConditions -Selection 'exclude' -GraphBaseUri $GraphBaseUri -EnabledMemberIds $enabledMemberIds -GroupCache $groupCache -RoleCache $roleCache
        $included.ExceptWith($excluded)
        $policyTargetedIds.UnionWith($included)
        }
    }
    catch {
        $conditionalAccessStatus = 'Unavailable'
        $conditionalAccessFailureReason = 'Microsoft Graph could not return Conditional Access policy details or resolve their user targeting.'
        $enabledConditionalAccessPolicyCount = $null
        $reportOnlyConditionalAccessPolicyCount = $null
        $disabledConditionalAccessPolicyCount = $null
        $enabledMfaPolicyCount = $null
        $authenticationStrengthPolicyCount = $null
        $policyTargetedIds = $null
        Write-Warning (
            "$conditionalAccessFailureReason $($_.Exception.Message)"
        )
    }

    $managedDeviceSnapshot = [pscustomobject][ordered]@{
        Status = 'Available'
        DeviceRecordCount = 0
        WindowsDeviceRecordCount = 0
        OperatingSystemCounts = @()
        OperatingSystemComplianceCounts = @()
        CompliantDeviceCount = 0
        NoncompliantDeviceCount = 0
        OtherComplianceStateDeviceCount = 0
        EncryptedDeviceCount = 0
        UnencryptedDeviceCount = 0
        EncryptionStateUnavailableDeviceCount = 0
        FailureReason = $null
    }
    try {
        $managedDevices = Get-MfaGraphCollection -Uri "$GraphBaseUri/v1.0/deviceManagement/managedDevices?`$select=operatingSystem,complianceState,isEncrypted&`$top=999"
        $managedDeviceSnapshot.DeviceRecordCount = $managedDevices.Count
        $operatingSystemCounts = @{}
        $operatingSystemComplianceCounts = @{}
        $managedDeviceSnapshot.WindowsDeviceRecordCount = @(
            $managedDevices | Where-Object {
                (Get-MfaGraphProperty -InputObject $_ -Name 'operatingSystem') -eq 'Windows'
            }
        ).Count
        foreach ($device in $managedDevices) {
            $operatingSystem = [string](Get-MfaGraphProperty -InputObject $device -Name 'operatingSystem')
            if (-not $operatingSystem) {
                $operatingSystem = 'Unknown'
            }
            if (-not $operatingSystemCounts.ContainsKey($operatingSystem)) {
                $operatingSystemCounts[$operatingSystem] = 0
            }
            $operatingSystemCounts[$operatingSystem]++
            $complianceState = Get-MfaGraphProperty -InputObject $device -Name 'complianceState'
            if (-not $complianceState) {
                $complianceState = 'unknown'
            }
            $complianceKey = "$operatingSystem|$complianceState"
            if (-not $operatingSystemComplianceCounts.ContainsKey($complianceKey)) {
                $operatingSystemComplianceCounts[$complianceKey] = 0
            }
            $operatingSystemComplianceCounts[$complianceKey]++
            if ($complianceState -eq 'compliant') {
                $managedDeviceSnapshot.CompliantDeviceCount++
            }
            elseif ($complianceState -eq 'noncompliant') {
                $managedDeviceSnapshot.NoncompliantDeviceCount++
            }
            else {
                $managedDeviceSnapshot.OtherComplianceStateDeviceCount++
            }

            $encrypted = Get-MfaGraphProperty -InputObject $device -Name 'isEncrypted'
            if ($encrypted -eq $true) {
                $managedDeviceSnapshot.EncryptedDeviceCount++
            }
            elseif ($encrypted -eq $false) {
                $managedDeviceSnapshot.UnencryptedDeviceCount++
            }
            else {
                $managedDeviceSnapshot.EncryptionStateUnavailableDeviceCount++
            }
        }
        $managedDeviceSnapshot.OperatingSystemCounts = @(
            foreach ($operatingSystem in $operatingSystemCounts.Keys | Sort-Object) {
                [pscustomobject][ordered]@{
                    OperatingSystem = $operatingSystem
                    Count = $operatingSystemCounts[$operatingSystem]
                }
            }
        )
        $managedDeviceSnapshot.OperatingSystemComplianceCounts = @(
            foreach ($complianceKey in $operatingSystemComplianceCounts.Keys | Sort-Object) {
                $complianceValues = $complianceKey.Split('|', 2)
                [pscustomobject][ordered]@{
                    OperatingSystem = $complianceValues[0]
                    ComplianceState = $complianceValues[1]
                    Count = $operatingSystemComplianceCounts[$complianceKey]
                }
            }
        )
    }
    catch {
        $managedDeviceSnapshot.Status = 'Unavailable'
        $managedDeviceSnapshot.FailureReason = 'Microsoft Graph could not return Intune managed-device details.'
        Write-Warning $managedDeviceSnapshot.FailureReason
    }

    $secureScoreSnapshot = [pscustomobject][ordered]@{
        Status = 'Available'
        CurrentScore = $null
        MaximumScore = $null
        CapturedAtUtc = $null
        FailureReason = $null
    }
    try {
        $secureScores = Get-MfaGraphCollection -Uri "$GraphBaseUri/v1.0/security/secureScores?`$top=1"
        if ($secureScores.Count -gt 0) {
            $secureScoreSnapshot.CurrentScore = Get-MfaGraphProperty -InputObject $secureScores[0] -Name 'currentScore'
            $secureScoreSnapshot.MaximumScore = Get-MfaGraphProperty -InputObject $secureScores[0] -Name 'maxScore'
            $secureScoreSnapshot.CapturedAtUtc = Get-MfaGraphProperty -InputObject $secureScores[0] -Name 'createdDateTime'
        }
        else {
            $secureScoreSnapshot.Status = 'Unavailable'
            $secureScoreSnapshot.FailureReason = 'Microsoft Graph returned no Secure Score record.'
        }
    }
    catch {
        $secureScoreSnapshot.Status = 'Unavailable'
        $secureScoreSnapshot.FailureReason = 'Microsoft Graph could not return Microsoft Secure Score.'
        Write-Warning $secureScoreSnapshot.FailureReason
    }

    $teamsSnapshot = [pscustomobject][ordered]@{
        Status = 'Available'
        TeamCount = 0
        FailureReason = $null
    }
    try {
        $groups = Get-MfaGraphCollection -Uri "$GraphBaseUri/v1.0/groups?`$select=id,resourceProvisioningOptions&`$top=999"
        $teamsSnapshot.TeamCount = @(
            $groups | Where-Object {
                @(
                    Get-MfaGraphProperty -InputObject $_ -Name 'resourceProvisioningOptions'
                ) -contains 'Team'
            }
        ).Count
    }
    catch {
        $teamsSnapshot.Status = 'Unavailable'
        $teamsSnapshot.FailureReason = 'Microsoft Graph could not return Microsoft 365 group details for Teams.'
        Write-Warning $teamsSnapshot.FailureReason
    }

    return [pscustomobject][ordered]@{
        SchemaVersion = 1
        TenantId = $TenantId
        GeneratedAtUtc = [DateTimeOffset]::UtcNow.ToString('o')
        Population = 'Enabled member users'
        UserCount = $users.Count
        EnabledMemberCount = $enabledMemberIds.Count
        LicensedUserCount = $licensedUserCount
        UnlicensedUserCount = $unlicensedUserCount
        UserTypeStatusCounts = @($userTypeStatusSummary)
        AssignedSkuUserCounts = @($assignedSkuSummary)
        EnabledGuestCount = $enabledGuestCount
        DisabledAccountCount = $disabledAccountCount
        Domains = $domainSnapshot
        ConditionalAccess = [pscustomobject][ordered]@{
            Status = $conditionalAccessStatus
            EnabledPolicyCount = $enabledConditionalAccessPolicyCount
            ReportOnlyPolicyCount = $reportOnlyConditionalAccessPolicyCount
            DisabledPolicyCount = $disabledConditionalAccessPolicyCount
            FailureReason = $conditionalAccessFailureReason
        }
        RegistrationDetailsStatus = $registrationDetailsStatus
        RegistrationDetailsFailureReason = $registrationDetailsFailureReason
        MfaRegisteredCount = $registeredCount
        MfaCapableCount = $capableCount
        MfaUnregisteredCount = $unregisteredCount
        RegistrationDetailsUnavailableCount = $registrationDetailsUnavailableCount
        EnabledMfaPolicyCount = $enabledMfaPolicyCount
        MfaPolicyTargetedMemberCount = if ($null -eq $policyTargetedIds) { $null } else { $policyTargetedIds.Count }
        MfaPolicyNotTargetedMemberCount = if ($null -eq $policyTargetedIds) { $null } else { $enabledMemberIds.Count - $policyTargetedIds.Count }
        EnabledAuthenticationStrengthPolicyCountNotCounted = $authenticationStrengthPolicyCount
        ManagedDevices = $managedDeviceSnapshot
        SecureScore = $secureScoreSnapshot
        Teams = $teamsSnapshot
    }
}
