# Microsoft 365 Business Premium Reference Architecture
## Solution Design Document (SDD)
### Version 1.0

**Document Type:** Reference Architecture Solution Design Document  
**Deployment Type:** Greenfield Microsoft 365 Deployment  
**Architecture Model:** Cloud-Only  
**Target Environment:** Shared Warehouse Operations + Office Workforce  
**Licensing Model:** Microsoft 365 Business Premium + Teams Rooms Basic

---

# Document Control

| Item | Value |
|--------|--------|
| Version | 1.0 |
| Status | Reference baseline; tenant-specific approval required |
| Author | Solution Architecture Reference |
| Review Cycle | Annual |
| Architecture Type | Cloud-Native |

---

# 1. Executive Summary

## Purpose

This Solution Design Document (SDD) defines the target-state architecture for a new Microsoft 365 deployment utilizing:

- Microsoft 365 Business Premium
- Microsoft Entra ID
- Microsoft Intune
- Windows Autopilot
- Microsoft Defender for Business
- Exchange Online
- SharePoint Online
- OneDrive for Business
- Microsoft Teams
- Microsoft Teams Rooms Basic
- Shared Warehouse Workstations

The architecture is designed around Microsoft Zero Trust principles and cloud-native management.

---

## Business Objectives

### Security

- Require MFA for all users
- Eliminate legacy authentication
- Enforce compliant device access
- Enable endpoint protection

### Operational Efficiency

- Automated workstation provisioning
- Centralized device management
- Reduced support costs
- Standardized endpoint configuration

### User Experience

- Seamless Microsoft 365 access
- Fast deployment of replacement devices
- Consistent application experience
- Secure collaboration tools

---

# 2. Scope

## In Scope

### Identity

- Microsoft Entra ID
- Microsoft Entra P1 Features
- Self-Service Password Reset
- Multi-Factor Authentication

### Device Management

- Microsoft Intune
- Windows Autopilot
- Compliance Policies
- Configuration Profiles

### Security

- Microsoft Defender for Business
- Conditional Access
- Security Baselines
- BitLocker

### Productivity

- Exchange Online
- SharePoint Online
- OneDrive
- Teams

### Meeting Spaces

- Microsoft Teams Rooms Basic

---

## Out of Scope

- On-Premises Active Directory
- Hybrid Identity
- Azure Virtual Desktop
- Microsoft Sentinel
- Microsoft Defender for Endpoint P2
- Microsoft Defender for Cloud Apps
- Third-Party MDM Platforms

---

# 3. Design Assumptions

## Identity

- No existing Active Directory infrastructure
- No hybrid identity requirements
- Cloud-only authentication

## Devices

- Windows 11 Pro or higher
- Corporate-owned devices
- Devices support Entra Join

## Licensing

### User Licenses

All users receive:

```text
Microsoft 365 Business Premium
```

### Room Licenses

Meeting room resource accounts receive:

```text
Microsoft Teams Rooms Basic
```

---

# 4. Architecture Principles

## Principle 1

### Identity is the Security Boundary

Every action must be attributable to an individual account.

Approved:

✅ Individual user accounts

Not Approved:

❌ Shared user accounts

---

## Principle 2

### Every Device Must Be Managed

All Windows devices must be:

- Entra Joined
- Intune Managed
- Defender Managed

---

## Principle 3

### Cloud-Native First

Preference Order:

1. Microsoft Native Services
2. SaaS Platforms
3. Hybrid Solutions
4. On-Premises Infrastructure

---

## Principle 4

### Least Privilege Access

Administrative permissions are granted only when required.

---

# 5. High-Level Logical Architecture

```text
┌─────────────────────────────────────────┐
│          Microsoft Entra ID             │
└─────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────┐
│         Conditional Access              │
│         MFA                             │
│         SSPR                            │
└─────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────┐
│           Microsoft Intune              │
└─────────────────────────────────────────┘
          │                    │
          ▼                    ▼

Office Devices       Warehouse Shared PCs
Entra Joined         Shared PC Mode
Intune Managed       Intune Managed

          │
          ▼

Microsoft Defender

          │
          ▼

Exchange Online
SharePoint Online
OneDrive
Microsoft Teams

          │
          ▼

Microsoft Teams Rooms Basic
```

---

# 6. Identity Architecture

## Administrative Accounts

Administrators receive:

### Standard User Account

```text
john.smith@company.com
```

### Administrative Account

```text
admin-john.smith@company.com
```

Administrative accounts should:

- Require MFA
- Be cloud-only
- Use dedicated privileged identities
- Have no day-to-day email usage

---

## Emergency Access Accounts

Required:

```text
ga-breakglass-01
ga-breakglass-02
```

Requirements:

- Cloud-only `onmicrosoft.com` identities with permanently active Global Administrator assignments for emergency use
- Phishing-resistant authentication, such as FIDO2 security keys, independent of routine administrator methods; credentials stored securely in separate locations
- Excluded from Conditional Access policies that could block or restrict emergency sign-in
- Sign-in and audit activity monitored and alerted; access tested at least every 90 days

---

# 7. Administrative Role Model

| Role | Purpose |
|--------|--------|
| Global Administrator | Strategic administration |
| Intune Administrator | Endpoint management |
| Exchange Administrator | Messaging administration |
| Teams Administrator | Teams administration |
| User Administrator | User lifecycle |
| Helpdesk Administrator | Tier 1 support |

---

# 8. Naming Standards

## Users

```text
firstname.lastname
```

Example:

```text
john.smith
```

---

## Devices

Office Workstation:

```text
OFF-PC-001
```

Warehouse Shared:

```text
WHS-SHR-001
```

Warehouse Fixed:

```text
WHS-PC-001
```

Teams Room:

```text
TMR-CONF-001
```

---

## Mailboxes

Shared Mailboxes:

```text
warehouse@
shipping@
hr@
finance@
```

---

# 9. Conditional Access Architecture

This is the proposed target state, not a statement that policies are enabled. Use [Volume 1, Section 9](../02-Implementation-Guide/Volume-1-Foundation-and-Identity.md#section-9---conditional-access) for exact assignments, pilot, exclusions, validation, and rollback.

| Policy | Intended production scope | Access control | Deployment dependency |
|---|---|---|---|
| `CA-Require-MFA-AllUsers` | All users, all resources | Require MFA | Register methods and validate guest and special-account access. |
| `CA-Block-Legacy-Authentication` | All users, all resources; legacy client categories | Block access | Inventory and remediate legacy clients. |
| `CA-Require-Compliant-Device` | Approved users; Office 365 suite | Require a compliant device | Volume 2 compliance and enrollment readiness. |
| `CA-Admin-Protection` | Selected built-in administrative roles and a governed group for other scoped administrators; all resources | Require MFA **and** a compliant device | Volume 2 administrator-device readiness. |

Exclude emergency access accounts from restrictive policies. Record other exceptions individually with compensating controls. Guest and Teams Rooms access, including Teams Rooms Basic licensing, require a separate compatibility review. Applicable policies combine; report-only does not enforce controls. Pilot each policy, enforce MFA and legacy protection when ready, and defer device-policy enforcement until the endpoint handoff.

---

# 10. Dynamic Group Strategy

## All Users

```text
(user.accountEnabled -eq true)
```

---

## Warehouse Users

```text
(user.department -eq "Warehouse")
```

---

## Office Users

```text
(user.department -eq "Office")
```

---

## Shared Warehouse Devices

```text
(device.deviceCategory -eq "WarehouseShared")
```

---

# 11. Intune Architecture

## MDM Authority

```text
Microsoft Intune
```

---

## Device Enrollment

```text
Microsoft Entra Join
```

Auto Enrollment:

```text
Enabled
```

---

## Device Categories

- Office Workstations
- Warehouse Shared
- Warehouse Fixed
- Executive Devices
- IT Devices
- Teams Rooms

---

# 12. Windows Autopilot Architecture

## Office Devices

Deployment Model:

```text
User Driven
```

---

## Warehouse Devices

Deployment Model:

```text
User Driven
```

Recommended due to flexibility and consistent support.

---

## Naming Convention

```text
OFF-%SERIAL%
WHS-%SERIAL%
WHS-SHR-%SERIAL%
```

---

# 13. Shared Warehouse Device Architecture

## Approved Design

```text
Shared PC Mode
```

---

## Shared Account Usage

```text
Not Allowed
```

---

## Shared PC Settings

| Setting | Value |
|----------|----------|
| Shared PC Mode | Enabled |
| Guest Accounts | Disabled |
| Account Management | Enabled |
| Storage Sense | Enabled |
| Profile Cleanup | Enabled |
| Local Admin Rights | Disabled |

---

## User Sign-In Model

```text
Individual User Sign-In
```

Example:

```text
user@company.com
```

---

# 14. Compliance Policies

## Requirements

- BitLocker Enabled
- Defender Running
- Firewall Enabled
- Secure Boot Enabled
- Supported Windows Build

---

## Enforcement

```text
Conditional Access
Require Compliant Device
```

---

# 15. Security Baselines

Deploy:

- Windows Security Baseline
- Microsoft Defender Baseline
- Microsoft Edge Baseline

Status:

✅ Required

---

# 16. Defender for Business Architecture

Enable:

- Endpoint Detection and Response
- Vulnerability Management
- Antivirus Protection
- Web Protection
- Automated Investigation
- Automated Remediation

---

## Attack Surface Reduction

Enable:

- Block Office Macros from Internet
- Block Credential Theft
- Block Executables from Email
- Block Malicious Scripts

---

# 17. Application Management

## Core Applications

Deploy Automatically:

- Microsoft 365 Apps
- Microsoft Teams
- Microsoft Edge
- OneDrive

---

## Warehouse Applications

Deploy via Intune:

- Warehouse Management System
- ERP Software
- Scanner Software
- Label Printing Software

---

# 18. Exchange Online Architecture

## DNS Security

Required:

- SPF
- DKIM
- DMARC

---

## Security Controls

Enable:

- Safe Links
- Safe Attachments
- Anti-Phishing
- Anti-Malware
- Impersonation Protection

---

# 19. SharePoint Architecture

## Site Collection Structure

- Operations
- Warehouse
- HR
- Finance
- Leadership

---

## Permission Model

Use:

```text
Owners
Members
Visitors
```

Avoid custom permissions.

---

# 20. OneDrive Architecture

## Office Devices

Known Folder Move:

✅ Enabled

---

## Warehouse Shared Devices

Known Folder Move:

❌ Disabled

Reason:

- Reduces profile complexity
- Improves sign-in experience
- Reduces sync overhead

---

# 21. Microsoft Teams Architecture

## Team Structure

- Operations
- Warehouse
- HR
- Finance
- Leadership

---

## Governance

Guest Access:

```text
Allowed With Approval
```

External Access:

```text
Business Justified Only
```

---

# 22. Teams Rooms Architecture

## Resource Accounts

Examples:

```text
confroom1@company.com
trainingroom@company.com
```

---

## Licensing

```text
Teams Rooms Basic
```

---

## Management

Primary:

- Teams Admin Center

Secondary:

- Vendor Management Platforms

Examples:

- Logitech Sync
- Poly Lens
- Neat Pulse
- Yealink Device Management

---

## Intune Management

Assumption:

```text
Not Enrolled
```

under Teams Rooms Basic licensing.

---

# 23. Pilot Plan

## Participants

- IT Staff
- Warehouse Supervisors
- Operations Managers

---

## Duration

```text
2-4 Weeks
```

---

## Validation Areas

- MFA
- Conditional Access
- Printer Access
- Application Deployment
- Shared PC Experience
- Exchange
- Teams

---

# 24. Production Rollout Plan

## Wave 1

IT

## Wave 2

Office Users

## Wave 3

Warehouse Supervisors

## Wave 4

Warehouse Workforce

## Wave 5

Meeting Rooms

---

# 25. Operational Runbooks

Develop:

- User Onboarding
- User Offboarding
- Password Reset
- Device Replacement
- Shared PC Recovery
- Teams Room Recovery
- Security Incident Response
- Break Glass Procedures

---

# 26. Success Criteria

- 100% Users Licensed
- 100% MFA Adoption
- 100% Entra Joined Devices
- 100% Intune Managed Devices
- 100% Defender Onboarded
- 100% BitLocker Adoption
- Conditional Access Enforced
- No Shared User Accounts
- Shared PC Mode Operational
- Teams Rooms Operational

---

# 27. Architectural Decision Record

| Decision | Approved Design |
|------------|------------|
| Identity Platform | Microsoft Entra ID |
| Device Management | Microsoft Intune |
| Provisioning | Windows Autopilot |
| Warehouse Model | Shared PC Mode |
| User Authentication | Individual Accounts |
| Security Platform | Defender for Business |
| Collaboration Platform | Microsoft Teams |
| Meeting Rooms | Teams Rooms Basic |
| Endpoint Join Type | Entra Joined |
| Identity Model | Cloud-Only |
| Conditional Access | Mandatory |
| MFA | Mandatory |

---

# Final Recommendation

This architecture represents a modern Microsoft 365 Business Premium deployment built around:

- Entra ID
- Intune
- Windows Autopilot
- Defender for Business
- Shared PC Mode
- Conditional Access
- Exchange Online
- SharePoint Online
- Teams
- Teams Rooms Basic

The design provides a secure, scalable, cloud-native platform suitable for office and warehouse operations while maintaining strong user accountability, centralized management, and simplified supportability.