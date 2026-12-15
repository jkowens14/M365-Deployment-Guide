function Get-DiscoveryGraphProperty {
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

function Get-DiscoveryGraphCollection {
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
        foreach ($item in @(Get-DiscoveryGraphProperty -InputObject $response -Name 'value')) {
            if ($null -ne $item) {
                $items.Add($item)
            }
        }
        $Uri = [string](Get-DiscoveryGraphProperty -InputObject $response -Name '@odata.nextLink')
    }
    return ,$items.ToArray()
}

function New-DiscoverySection {
    param(
        [Parameter(Mandatory)]
        [string]$FailureReason
    )
    return [pscustomobject][ordered]@{
        Status = 'Unavailable'
        FailureReason = $FailureReason
    }
}

function Assert-DiscoveryTenantContext {
    param(
        [Parameter(Mandatory)]
        [string]$TenantId,
        [AllowNull()]
        [object]$Context
    )

    if (-not $Context -or -not $Context.TenantId) {
        throw 'Microsoft Graph context could not be established.'
    }
    if ($Context.TenantId -ne $TenantId) {
        throw "Unexpected tenant selected. Expected '$TenantId', received '$($Context.TenantId)'."
    }
}

function Get-TenantDiscoverySnapshot {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string]$TenantId,
        [Parameter(Mandatory)]
        [string]$GraphBaseUri
    )

    $GraphBaseUri = $GraphBaseUri.TrimEnd('/')
    $tenant = New-DiscoverySection 'Microsoft Graph could not return organization details.'
    $licensing = New-DiscoverySection 'Microsoft Graph could not return subscribed license details.'
    $roles = New-DiscoverySection 'Microsoft Graph could not return directory role assignments.'
    $intune = New-DiscoverySection 'Microsoft Graph could not return Intune policy inventory.'
    $teams = New-DiscoverySection 'Microsoft Graph could not return Teams group details.'
    $sharePoint = New-DiscoverySection 'SharePoint site inventory requires Sites.Read.All application permission; delegated Graph access is not supported by this endpoint.'
    $exchange = New-DiscoverySection 'Exchange mailbox inventory requires an available, connected Exchange Online module.'
    $azure = New-DiscoverySection 'Azure inventory requires an available Azure PowerShell context with Reader access.'

    try {
        $organizations = Get-DiscoveryGraphCollection `
            -Uri "$GraphBaseUri/v1.0/organization?`$select=id,displayName,verifiedDomains"
        if ($organizations.Count -ne 1) {
            throw 'Microsoft Graph did not return exactly one organization.'
        }
        $organization = $organizations[0]
        $domainRecords = @(
            Get-DiscoveryGraphProperty -InputObject $organization -Name 'verifiedDomains'
        )
        $domains = @(
            foreach ($domain in $domainRecords) {
                $domainName = [string](Get-DiscoveryGraphProperty -InputObject $domain -Name 'name')
                if ($domainName) {
                    $domainName
                }
            }
        )
        $domainDetails = @(
            foreach ($domain in $domainRecords) {
                $domainName = [string](Get-DiscoveryGraphProperty -InputObject $domain -Name 'name')
                if ($domainName) {
                    [pscustomobject][ordered]@{
                        Name = $domainName
                        IsVerified = Get-DiscoveryGraphProperty -InputObject $domain -Name 'isVerified'
                        IsDefault = Get-DiscoveryGraphProperty -InputObject $domain -Name 'isDefault'
                    }
                }
            }
        )
        $defaultDomain = @(
            foreach ($domain in $domainRecords) {
                if ((Get-DiscoveryGraphProperty -InputObject $domain -Name 'isDefault') -eq $true) {
                    [string](Get-DiscoveryGraphProperty -InputObject $domain -Name 'name')
                }
            }
        ) | Select-Object -First 1
        $primaryDomain = $defaultDomain
        if (-not $primaryDomain) { $primaryDomain = $domains | Select-Object -First 1 }
        $tenant = [pscustomobject][ordered]@{
            Status = 'Available'
            DisplayName = [string](Get-DiscoveryGraphProperty -InputObject $organization -Name 'displayName')
            TenantId = [string](Get-DiscoveryGraphProperty -InputObject $organization -Name 'id')
            PrimaryDomain = [string]$primaryDomain
            DefaultDomain = [string]$defaultDomain
            VerifiedDomains = @($domains | Sort-Object -Unique)
            DomainDetails = @($domainDetails | Sort-Object Name -Unique)
            FailureReason = $null
        }
    }
    catch {
        Write-Warning "Organization discovery unavailable: $($_.Exception.Message)"
    }

    try {
        $skus = Get-DiscoveryGraphCollection `
            -Uri "$GraphBaseUri/v1.0/subscribedSkus?`$select=skuId,skuPartNumber,consumedUnits,prepaidUnits,capabilityStatus"
        $items = @(
            foreach ($sku in $skus) {
                $prepaid = Get-DiscoveryGraphProperty -InputObject $sku -Name 'prepaidUnits'
                $enabled = Get-DiscoveryGraphProperty -InputObject $prepaid -Name 'enabled'
                $suspended = Get-DiscoveryGraphProperty -InputObject $prepaid -Name 'suspended'
                $consumedUnits = Get-DiscoveryGraphProperty -InputObject $sku -Name 'consumedUnits'
                if (
                    $null -eq $enabled -or
                    [int]$enabled -lt 0 -or
                    $null -eq $consumedUnits -or
                    [int]$consumedUnits -lt 0 -or
                    ($null -ne $suspended -and [int]$suspended -lt 0)
                ) {
                    throw 'Microsoft Graph returned an invalid license quantity.'
                }
                [pscustomobject][ordered]@{
                    SkuPartNumber = [string](Get-DiscoveryGraphProperty -InputObject $sku -Name 'skuPartNumber')
                    SkuId = [string](Get-DiscoveryGraphProperty -InputObject $sku -Name 'skuId')
                    Assigned = [int]$consumedUnits
                    ConsumedUnits = [int]$consumedUnits
                    EnabledUnits = [int]$enabled
                    SuspendedUnits = if ($null -eq $suspended) { 0 } else { [int]$suspended }
                    Available = [Math]::Max(0, [int]$enabled - [int]$consumedUnits)
                    CapabilityStatus = [string](Get-DiscoveryGraphProperty -InputObject $sku -Name 'capabilityStatus')
                }
            }
        )
        $licensing = [pscustomobject][ordered]@{
            Status = 'Available'
            Items = @($items | Sort-Object SkuPartNumber)
            FailureReason = $null
        }
    }
    catch {
        Write-Warning "License discovery unavailable: $($_.Exception.Message)"
    }

    try {
        $definitions = Get-DiscoveryGraphCollection `
            -Uri "$GraphBaseUri/v1.0/roleManagement/directory/roleDefinitions"
        $definitionNames = @{}
        foreach ($definition in $definitions) {
            $definitionId = [string](Get-DiscoveryGraphProperty -InputObject $definition -Name 'id')
            $displayName = [string](Get-DiscoveryGraphProperty -InputObject $definition -Name 'displayName')
            if ($definitionId -and $displayName) {
                $definitionNames[$definitionId] = $displayName
            }
        }
        $assignments = Get-DiscoveryGraphCollection `
            -Uri "$GraphBaseUri/v1.0/roleManagement/directory/roleAssignments?`$select=roleDefinitionId,principalId&`$expand=principal"
        $counts = @{}
        foreach ($assignment in $assignments) {
            $roleId = [string](Get-DiscoveryGraphProperty -InputObject $assignment -Name 'roleDefinitionId')
            if (-not $definitionNames.ContainsKey($roleId)) {
                continue
            }
            $principal = Get-DiscoveryGraphProperty -InputObject $assignment -Name 'principal'
            $principalType = [string](Get-DiscoveryGraphProperty -InputObject $principal -Name '@odata.type')
            if ($principalType -eq '#microsoft.graph.servicePrincipal') {
                continue
            }
            $principalType = switch ($principalType) {
                '#microsoft.graph.user' { 'User' }
                '#microsoft.graph.group' { 'Group' }
                default {
                    throw "Microsoft Graph returned an unsupported directory role principal type: '$principalType'."
                }
            }
            if (-not $counts.ContainsKey($roleId)) {
                $counts[$roleId] = @{ User = 0; Group = 0 }
            }
            $counts[$roleId][$principalType]++
        }
        $roleItems = @(
            foreach ($roleId in $counts.Keys) {
                [pscustomobject][ordered]@{
                    Name = $definitionNames[$roleId]
                    UserAssignments = $counts[$roleId].User
                    GroupAssignments = $counts[$roleId].Group
                }
            }
        )
        $roles = [pscustomobject][ordered]@{
            Status = 'Available'
            Items = @($roleItems | Sort-Object Name)
            FailureReason = $null
        }
    }
    catch {
        Write-Warning "Directory role discovery unavailable: $($_.Exception.Message)"
    }

    try {
        $compliance = Get-DiscoveryGraphCollection `
            -Uri "$GraphBaseUri/v1.0/deviceManagement/deviceCompliancePolicies?`$select=id&`$top=999"
        $configurations = Get-DiscoveryGraphCollection `
            -Uri "$GraphBaseUri/v1.0/deviceManagement/deviceConfigurations?`$select=id&`$top=999"
        $intune = [pscustomobject][ordered]@{
            Status = 'Available'
            CompliancePolicyCount = $compliance.Count
            DeviceConfigurationProfileCount = $configurations.Count
            FailureReason = $null
        }
    }
    catch {
        Write-Warning "Intune policy discovery unavailable: $($_.Exception.Message)"
    }

    try {
        $groups = Get-DiscoveryGraphCollection `
            -Uri "$GraphBaseUri/v1.0/groups?`$select=resourceProvisioningOptions,visibility&`$top=999"
        $teamGroups = @(
            $groups | Where-Object {
                @(
                    Get-DiscoveryGraphProperty -InputObject $_ -Name 'resourceProvisioningOptions'
                ) -contains 'Team'
            }
        )
        $teams = [pscustomobject][ordered]@{
            Status = 'Available'
            TeamCount = $teamGroups.Count
            PublicTeamCount = @(
                $teamGroups | Where-Object {
                    (Get-DiscoveryGraphProperty -InputObject $_ -Name 'visibility') -eq 'Public'
                }
            ).Count
            PrivateTeamCount = @(
                $teamGroups | Where-Object {
                    (Get-DiscoveryGraphProperty -InputObject $_ -Name 'visibility') -eq 'Private'
                }
            ).Count
            OtherVisibilityTeamCount = @(
                $teamGroups | Where-Object {
                    (Get-DiscoveryGraphProperty -InputObject $_ -Name 'visibility') -notin @('Public', 'Private')
                }
            ).Count
            FailureReason = $null
        }
    }
    catch {
        Write-Warning "Teams discovery unavailable: $($_.Exception.Message)"
    }

    try {
        $sites = Get-DiscoveryGraphCollection `
            -Uri "$GraphBaseUri/v1.0/sites/getAllSites"
        $sharePointSiteCount = 0
        $oneDriveSiteCount = 0
        $unclassifiedSiteCount = 0
        foreach ($site in $sites) {
            $isPersonalSite = Get-DiscoveryGraphProperty -InputObject $site -Name 'isPersonalSite'
            if ($isPersonalSite -eq $true) {
                $oneDriveSiteCount++
            }
            elseif ($isPersonalSite -eq $false) {
                $sharePointSiteCount++
            }
            else {
                $unclassifiedSiteCount++
            }
        }
        $sharePoint = [pscustomobject][ordered]@{
            Status = 'Available'
            TotalSiteCount = $sites.Count
            SiteCount = $sharePointSiteCount
            OneDriveSiteCount = $oneDriveSiteCount
            UnclassifiedSiteCount = $unclassifiedSiteCount
            FailureReason = $null
        }
    }
    catch {
        $sharePoint.FailureReason = 'SharePoint site inventory requires Sites.Read.All application permission; delegated Graph access is not supported by this endpoint.'
        Write-Warning "SharePoint discovery unavailable: $($_.Exception.Message)"
    }

    if (Get-Command Get-EXOMailbox -ErrorAction SilentlyContinue) {
        try {
            $mailboxTypes = @(
                Get-EXOMailbox -ResultSize Unlimited -Properties RecipientTypeDetails |
                    ForEach-Object { [string]$_.RecipientTypeDetails }
            )
            $exchange = [pscustomobject][ordered]@{
                Status = 'Available'
                UserMailboxCount = @($mailboxTypes | Where-Object { $_ -eq 'UserMailbox' }).Count
                SharedMailboxCount = @($mailboxTypes | Where-Object { $_ -eq 'SharedMailbox' }).Count
                ResourceMailboxCount = @(
                    $mailboxTypes | Where-Object { $_ -in @('RoomMailbox', 'EquipmentMailbox') }
                ).Count
                FailureReason = $null
            }
        }
        catch {
            $exchange.FailureReason = 'Exchange Online mailbox inventory could not be read; verify the connection and recipient read role.'
            Write-Warning "Exchange discovery unavailable: $($_.Exception.Message)"
        }
    }

    if (
        (Get-Command Get-AzContext -ErrorAction SilentlyContinue) -and
        (Get-Command Get-AzSubscription -ErrorAction SilentlyContinue) -and
        (Get-Command Get-AzResource -ErrorAction SilentlyContinue)
    ) {
        try {
            $azContext = Get-AzContext -ErrorAction Stop
            if (-not $azContext -or -not $azContext.Account) {
                throw 'No authenticated Azure PowerShell context is available.'
            }
            $subscriptions = @(Get-AzSubscription -ErrorAction Stop)
            $resourceCounts = @{}
            foreach ($subscription in $subscriptions) {
                $resources = @(
                    Get-AzResource -SubscriptionId $subscription.Id -ErrorAction Stop
                )
                foreach ($resource in $resources) {
                    $resourceType = [string]$resource.ResourceType
                    if ($resourceType) {
                        if (-not $resourceCounts.ContainsKey($resourceType)) {
                            $resourceCounts[$resourceType] = 0
                        }
                        $resourceCounts[$resourceType]++
                    }
                }
            }
            $azure = [pscustomobject][ordered]@{
                Status = 'Available'
                SubscriptionCount = $subscriptions.Count
                ResourceCount = ($resourceCounts.Values | Measure-Object -Sum).Sum
                ResourceTypeCounts = @(
                    foreach ($resourceType in $resourceCounts.Keys | Sort-Object) {
                        [pscustomobject][ordered]@{
                            ResourceType = $resourceType
                            Count = $resourceCounts[$resourceType]
                        }
                    }
                )
                FailureReason = $null
            }
            if ($null -eq $azure.ResourceCount) {
                $azure.ResourceCount = 0
            }
        }
        catch {
            $azure.FailureReason = 'Azure subscription or resource inventory could not be read; verify the signed-in context and Reader access.'
            Write-Warning "Azure discovery unavailable: $($_.Exception.Message)"
        }
    }

    return [pscustomobject][ordered]@{
        SchemaVersion = 1
        TenantId = $TenantId
        GeneratedAtUtc = [DateTimeOffset]::UtcNow.ToString('o')
        Tenant = $tenant
        Licensing = $licensing
        DirectoryRoles = $roles
        Intune = $intune
        Teams = $teams
        SharePoint = $sharePoint
        Exchange = $exchange
        Azure = $azure
    }
}
