# Current State vs Target State

## Assessment Information

| Item | Value |
|--------|--------|
| Organization | |
| Assessment Date | |
| Assessor | |
| Tenant Health Score | |

---

# Executive Summary

## Current State

Summary of current tenant condition.

<!-- DISCOVERY-REVIEW:START -->
_Discovery evidence review has not been applied._
<!-- DISCOVERY-REVIEW:END -->

---

## Target State

Reference target: the approved Greenfield Microsoft 365 Business Premium architecture for a cloud-only office and shared-warehouse environment. The intended state uses Microsoft Entra ID, Intune, Defender for Business, and Exchange, SharePoint, OneDrive, and Teams with Zero Trust controls. Confirm applicability, licensing, and approved tenant-specific exceptions before treating these reference targets as requirements.

---

# Gap Matrix

| Area | Current State | Target State | Gap | Priority |
|--------|--------|--------|--------|--------|
| MFA | | Require MFA for all users; exclude emergency accounts only where needed | | |
| Break Glass Accounts | | 2 Configured | | |
| Conditional Access | | MFA, legacy-auth blocking, compliant-device, and admin-protection policies deployed and validated | | |
| BitLocker | | All managed Windows devices encrypted; recovery keys escrowed in Entra ID | | |
| Defender | | Defender for Business and endpoint protection deployed to managed devices | | |
| Intune | | Managed Windows devices enrolled, compliant, baselined, and updated | | |
| Exchange Security | | SPF/DKIM/DMARC | | |
| Teams Governance | | Standardized | | |
| SharePoint Governance | | Standardized | | |

_Dated Maester observations in Current State are generated from directly matching test titles and service metadata and link to the report. They are not verified gap determinations. Maester observations refresh on later imports while manually entered current-state text is preserved. Validate observations, target state, gap, and priority._

<!-- REMEDIATION-PRIORITY-SUMMARY:START -->
## Remediation Summary

Import Maester results to calculate open and closed totals by area and priority from the tenant remediation tracker.
<!-- REMEDIATION-PRIORITY-SUMMARY:END -->

---

# Identity

## Current State

-

## Target State

- Cloud-only Entra ID tenant with the corporate domain verified; use SSPR and an Authenticator registration campaign.
- Require MFA for all users. Stage Conditional Access in report-only mode, validate impact, then enable; exclude the two cloud-only emergency accounts only where needed to preserve access.
- Block legacy authentication. Require compliant devices for Exchange Online, SharePoint Online, and Teams; protect administrative access with MFA and compliant-device controls.
- Maintain two tested emergency-access accounts with unique credentials stored separately; use least-privilege roles and time-bound elevation through PIM where licensed.

Reference: Greenfield Volume 1 - Foundation and Identity (Sections 3-9).

## Gap

-

---

# Endpoint Management

## Current State

-

## Target State

- Intune is the active MDM authority and all in-scope managed Windows devices are enrolled and report compliance.
- Device compliance requires BitLocker, Secure Boot, Firewall, Antivirus, and Defender; mark noncompliant devices immediately.
- Deploy BitLocker silently with AES-256 and escrow recovery keys in Entra ID. Apply Windows and Edge security baselines, Autopilot, standard configuration profiles, and update rings.

Reference: Greenfield Volume 2 - Endpoint Management (Sections 1, 4-10).

## Gap

-

---

# Security

## Current State

-

## Target State

- Microsoft Defender for Business is licensed and deployed; managed endpoints are onboarded and EDR sensors report healthy.
- Enable real-time and cloud-delivered protection, tamper protection, behavior monitoring, and automatic sample submission; schedule daily quick scans and weekly full scans.
- Deploy ASR rules in audit mode first, then move validated rules to block mode. Maintain security monitoring and documented incident-response procedures.

Reference: Greenfield Volume 3 - Security (Sections 1-5 and 12).

## Gap

-

---

# Collaboration

## Current State

-

## Target State

- Exchange Online mail flow is validated for internal and external delivery; accepted domains, connectors, and mail-flow rules are reviewed. Provision approved shared and resource mailboxes with assigned owners.
- SharePoint sites use defined Owners, Members, and Visitors access rather than ad hoc permissions. Configure OneDrive sync, Known Folder Move, and sharing controls; exclude shared warehouse devices from Known Folder Move.
- Standardize Teams creation, ownership, guest and external access, meeting, and messaging policies. Limit federation to approved domains; deploy Teams Rooms Basic where in scope.

Reference: Greenfield Volume 4 - Collaboration (Sections 1-7).

## Gap

-
