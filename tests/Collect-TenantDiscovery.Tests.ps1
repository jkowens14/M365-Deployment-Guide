$ErrorActionPreference = 'Stop'
$expectedTenantId = '11111111-1111-4111-8111-111111111111'
$global:MockTenantId = $expectedTenantId
$global:UnexpectedGraphCall = $false
$global:MockContextScope = ''

function Connect-MgGraph {
    param(
        [string[]]$Scopes,
        [string]$TenantId,
        [string]$ContextScope,
        [switch]$NoWelcome,
        [switch]$UseDeviceCode
    )
    $global:MockContextScope = $ContextScope
}

function Get-MgContext {
    return [pscustomobject]@{
        TenantId = $global:MockTenantId
        Environment = 'Global'
        AuthType = 'Delegated'
        Scopes = @('Organization.Read.All')
    }
}

function Get-MgEnvironment {
    param([string]$Name)
    return [pscustomobject]@{ GraphEndpoint = 'https://graph.microsoft.com' }
}

function Invoke-MgGraphRequest {
    param([string]$Method, [string]$Uri)
    $global:UnexpectedGraphCall = $true
    throw "Unexpected Graph request during WhatIf: $Uri"
}

function Disconnect-MgGraph {}

$runner = Join-Path $PSScriptRoot '../Tools/Maester/Collect-TenantDiscovery.ps1'
$tenantRoot = Join-Path ([System.IO.Path]::GetTempPath()) ("m365-discovery-test-{0}" -f [guid]::NewGuid())

$global:MockTenantId = '22222222-2222-4222-8222-222222222222'
$mismatchDetected = $false
$mismatchMessage = ''
try {
    & $runner -TenantId $expectedTenantId -TenantRoot $tenantRoot -WhatIf
}
catch {
    $mismatchMessage = $_.Exception.Message
    $mismatchDetected = $mismatchMessage -match 'Unexpected tenant selected'
}
if (-not $mismatchDetected) {
    throw "The standalone runner must reject a mismatched connected tenant. Caught: $mismatchMessage"
}

$global:MockTenantId = $expectedTenantId
& $runner -TenantId $expectedTenantId -TenantRoot $tenantRoot -WhatIf
if ($global:UnexpectedGraphCall) {
    throw 'WhatIf must not perform Graph collection.'
}
if ($global:MockContextScope -ne 'Process') {
    throw 'The standalone collector should keep Graph tokens scoped to its process.'
}
if (Test-Path -LiteralPath $tenantRoot) {
    throw 'WhatIf must not create tenant evidence or worksheet files.'
}

Remove-Variable MockTenantId, UnexpectedGraphCall, MockContextScope -Scope Global
Write-Output 'Standalone discovery runner safety tests passed.'
