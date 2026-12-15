# Discovery Process

## Automated Discovery

Run [Run-Baseline.ps1](../../Tools/Maester/Run-Baseline.ps1) to collect a read-only aggregate inventory before Maester tests. The importer creates tenant-specific copies of the discovery documents under `Brownfield/Tenants/<tenant-key>/Discovery/`, fills matching worksheet fields when the snapshot has the required data, and refreshes the **Automated Discovery** section. Auto-filled cells carry hidden markers so later imports can refresh them; unmarked assessor-entered values and notes are preserved. Remove a cell's `DISCOVERY-FIELD` markers to take ownership of that value. Fields requiring detail the collector does not gather remain for manual assessment.

To refresh discovery without running Maester, use [Collect-TenantDiscovery.ps1](../../Tools/Maester/Collect-TenantDiscovery.ps1) from the repository root:

```powershell
pwsh -File ./Tools/Maester/Collect-TenantDiscovery.ps1 `
  -TenantId "<tenant-guid>"
```

Use PowerShell 7 with `Microsoft.Graph.Authentication` and Python 3 installed. The script signs in to Microsoft Graph with process-scoped token storage, verifies the connected tenant ID, writes a timestamped package under `Brownfield/Tenants/<tenant-key>/Discovery/Evidence/`, and refreshes the generated worksheet sections. Graph authentication context is not persisted between PowerShell processes, so a run may require signing in again. Pass `-TenantKey "<stable-alias>"` if you want to keep an existing workspace name after a domain change. Use `-TenantRoot "<approved-local-path>"` to store the workspace outside the repository; the dashboard will continue to use the default repository tenant root. Use `-UseDeviceCode` only where your tenant allows device-code sign-in.

Each run generates aggregate CSV summaries (`verified-domains.csv`, `license-summary.csv`, `user-summary.csv`, `role-summary.csv`, `conditional-access-summary.csv`, `mfa-registration-summary.csv`, and `device-summary.csv`), `tenant-summary.json`, a collection manifest and summary, and a detailed review-only `tenant-profile-draft.md`. Policy/configuration JSON is collected by default, including Conditional Access, authentication methods, Intune policies/configurations, Secure Score, and SharePoint root-site metadata. Policy files can contain tenant-sensitive policy assignments and should be stored in an approved location. User, device, MFA-registration, group, and directory-role-member identifier exports are separate and require `-IncludeDetailedData`; those files can expose personal and tenant-sensitive information and should be used only in approved restricted storage.

The aggregate inventory includes organization and verified-domain details, subscribed license quantities and assigned-user totals, user-type/account-status counts, active directory-role assignments, MFA/Conditional Access aggregates, managed-device operating-system/compliance totals, Intune policy counts, Teams visibility totals, and Secure Score. Aggregate reports omit user, device, and group identifiers. SharePoint site totals require an approved Graph app-only connection with `Sites.Read.All`; Microsoft Graph does not support delegated access for the tenant-wide `getAllSites` endpoint. Exchange mailbox and Azure subscription/resource totals are collected only when their PowerShell modules are already connected; the collector does not sign in to those services automatically. Each source reports **Unavailable** when access or a supported connection is missing; unavailable data is unknown, not zero.

The collector creates `assessment-refresh-review.md` and `assessment-refresh.json` with evidence-linked current-state observations and potential gaps to validate, then automatically refreshes only the managed **Discovery Evidence Review** section in `Brownfield/Tenants/<tenant-key>/Assessments/Current-State-vs-Target-State.md`. Maester imports do the same from their latest tenant snapshot. Each run backs up the prior tenant assessment in that run's evidence folder. Potential gaps remain prompts, not findings; automation does not assign gap status, priority, owner, accepted risk, or remediation. The gap matrix and assessor-authored content remain untouched.

The discovery-only command requests delegated read scopes for organization, users, directory roles, Conditional Access, Intune, Secure Score, and groups. Admin consent or supported directory roles may be needed. It marks an endpoint unavailable when the signed-in context cannot read it; the `getAllSites` endpoint requires an approved app-only `Sites.Read.All` connection and is not satisfied by this command's delegated sign-in. Exchange inventory requires an established Exchange Online connection and recipient read access. Azure inventory requires an established Azure PowerShell context with Reader access on the subscriptions in scope. Review the current Microsoft documentation and your organization's approval process before granting consent or access.

Use the local dashboard's **Discovery assessment** view to select and edit a tenant-specific Markdown document. After an external collection, use **Reload latest** to fetch the current file from disk; unsaved editor changes must be discarded to reload. These documents remain local under the tenant workspace, which is ignored by Git by default.

---

## Manual Discovery

Review:

- Teams Governance
- SharePoint Governance
- Licensing
- Azure Resources
- Exchange mail-flow and protection policies
- Break-glass accounts and recovery processes
- Policy assignment, exclusions, and effective behavior

---

## Interviews

Discuss with:

- IT Administration
- Security
- Support Team
- Business Stakeholders

Automated discovery is a starting inventory, not a completed assessment. Record validation evidence, applicability, exceptions, and business context in the tenant's discovery documents.