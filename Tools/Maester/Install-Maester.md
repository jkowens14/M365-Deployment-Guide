# Install Maester

Maester is a Microsoft 365 security test framework. Installation should be performed in an approved administrative workstation or test runner with network access to Microsoft 365.

## Prerequisites

- PowerShell 7.4 or later
- Python 3.9 or later available as `python3` or `python` on `PATH` for the scripted baseline
- Internet access to the PowerShell Gallery
- An account with tenant read permissions appropriate to the test scope
- A change-controlled location for reports and exported evidence

## Install

```powershell
Install-Module -Name Maester -Scope CurrentUser -Force
Import-Module Maester
Get-Module Maester
```

If the environment requires an internal repository or signed modules, follow the organization's PowerShell Gallery proxy and trust policy instead.

## Authentication

Use an approved authentication method and least-privilege access. Do not place credentials in scripts or repository files.

```powershell
# Use an organization-approved interactive or workload authentication method.
Connect-Maester
```

The interactive account must consent to, or be assigned, the Microsoft Graph read permissions required by the test suite. If a previously granted session has insufficient permissions, disconnect it before reconnecting:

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

The complete scope list depends on the Maester version and tests selected. If an administrator cannot grant tenant-wide consent, ask the appropriate Entra administrator to grant and approve the permissions. Some tests may remain unavailable until all required read permissions are granted.

Verify the signed-in tenant and account before running tests:

```powershell
Get-MgContext
```

## Verification

- Confirm the Maester module loads.
- Run `python --version` or `python3 --version` and confirm a working Python 3.9 or later is available. On Windows, Microsoft Store app execution aliases can appear on `PATH` without a working Python installation; install Python and add it to `PATH`, or disable the aliases in Windows Settings if they interfere.
- Confirm the correct tenant context.
- Confirm required Microsoft Graph permissions are consented.
- Run a limited test set before a full assessment.

Do not store access tokens or exported tenant evidence in source control.