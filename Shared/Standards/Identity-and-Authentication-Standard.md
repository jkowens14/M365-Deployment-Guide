---
title: Identity and Authentication Standard
version: 1.0
classification: Standard
owner: IT Architecture
applies_to: Microsoft 365 Business Premium
---

# Identity and Authentication Standard

## Purpose

This document defines the standard identity, authentication, MFA, Conditional Access, Self-Service Password Reset (SSPR), and exception account architecture for Microsoft 365 Business Premium environments.

---

# Design Principles

## Identity is the Security Boundary

Every action performed in Microsoft 365 should be attributable to a unique identity.

### Requirements

- Individual user accounts only
- No shared user accounts
- Separate privileged accounts for administrators
- Dedicated service accounts for applications
- Dedicated resource accounts for Teams Rooms

---

## Zero Trust

Access decisions are based on:

- User identity
- Authentication strength
- Device trust
- Risk evaluation

---

# Security Defaults

## Standard

```text
Disabled
```

### Rationale

Business Premium includes Microsoft Entra ID P1 licensing which supports Conditional Access.

Conditional Access provides:

- Granular security controls
- Resource account exemptions
- Service account exemptions
- Device compliance requirements
- BYOD controls

Security Defaults do not support these deployment models.

---

# Authentication Methods

## Approved Authentication Methods

### Microsoft Authenticator

```text
Enabled
```

Primary authentication method.

---

### Temporary Access Pass (TAP)

```text
Enabled
```

Used for:

- New user onboarding
- Passwordless deployment
- Recovery scenarios

---

### FIDO2 Security Keys

```text
Enabled
```

Recommended for:

- Administrators
- High-risk users

---

### Windows Hello for Business

```text
Enabled
```

Recommended for:

- Corporate Windows devices

---

## Optional Methods

### SMS

```text
Optional
```

May be used during transition periods.

---

## Discouraged Methods

### Voice Calls

```text
Disabled when practical
```

---

# MFA Registration

## Registration Campaign

### Configuration

```text
Enabled
```

### Target Users

```text
All Human Users
```

### Excluded Accounts

```text
Break Glass Accounts
Teams Rooms Accounts
HVE Accounts
Service Accounts
```

### Success Criteria

```text
100% MFA Registration
```

---

# Self-Service Password Reset (SSPR)

## Configuration

```text
Enabled
```

### Scope

```text
All Human Users
```

### Authentication Methods Required

```text
2
```

### Combined Registration

```text
Enabled
```

Users register once for:

- MFA
- Password Reset

---

## Excluded Accounts

### Break Glass Accounts

```text
Excluded
```

### Teams Rooms Resource Accounts

```text
Excluded
```

### HVE Accounts

```text
Excluded
```

### Service Accounts

```text
Excluded
```

---

# Identity Types

## Human Users

Examples:

```text
john.smith@company.com
```

Requirements:

```text
MFA Required
SSPR Enabled
Registration Campaign Enabled
```

---

## Administrative Users

Examples:

```text
admin-john.smith@company.com
```

Requirements:

```text
MFA Required
Compliant Device Required
SSPR Enabled
```

Preferred Methods:

```text
Microsoft Authenticator
FIDO2 Security Keys
```

---

## Break Glass Accounts

Examples:

```text
ga-breakglass-01
ga-breakglass-02
```

Requirements:

```text
Global Administrator
20+ Character Password
Stored Securely
```

Excluded From:

```text
MFA
Conditional Access
Registration Campaign
SSPR
```

Used only for emergency access.

---

## Teams Rooms Resource Accounts

Examples:

```text
mtr-room1@company.com
mtr-trainingroom@company.com
```

Requirements:

```text
Dedicated Resource Accounts
No Interactive User Access
```

Excluded From:

```text
User MFA Policies
Registration Campaigns
SSPR
```

Managed using dedicated Conditional Access policies.

---

## HVE Accounts

Examples:

```text
hve-scan-whse01@company.com
hve-printer-shipping01@company.com
```

Requirements:

```text
Dedicated Accounts
Strong Random Password
No Interactive Use
```

Excluded From:

```text
User MFA Policies
Registration Campaigns
SSPR
```

---

## Service Accounts

Examples:

```text
svc-appintegration
svc-monitoring
```

Requirements:

```text
Dedicated Purpose
No Interactive Use
Strong Credential Management
```
---

# Identity Governance Groups

## Purpose

All identity-related controls should be assigned through security groups rather than direct user assignment whenever possible.

This simplifies administration, reporting, onboarding, offboarding, and exception management.

---

# Required Identity Groups

## SG-Human-Users

Purpose:

```text
All Human User Accounts
```

Includes:

```text
Office Users
Warehouse Users
Executives
Managers
Administrative Users
```

Excludes:

```text
Break Glass Accounts
Teams Rooms Accounts
HVE Accounts
Service Accounts
```

Used By:

```text
SSPR
MFA Registration Campaign
CA-Require-MFA-AllUsers
```

---

## SG-Administrators

Purpose:

```text
All Privileged Administrative Accounts
```

Includes:

```text
Global Administrators
Intune Administrators
Exchange Administrators
Teams Administrators
Privileged Role Administrators
```

Used By:

```text
CA-Admin-Protection
Administrative Reporting
Privileged Access Reviews
```

---

## SG-BreakGlass-Accounts

Purpose:

```text
Emergency Access Accounts
```

Includes:

```text
ga-breakglass-01
ga-breakglass-02
```

Used By:

```text
Conditional Access Exclusions
Emergency Access Monitoring
```

---

## SG-TeamsRooms-Accounts

Purpose:

```text
Microsoft Teams Rooms Resource Accounts
```

Examples:

```text
mtr-room1@company.com
mtr-trainingroom@company.com
```

Used By:

```text
CA-TeamsRooms
Conditional Access Exclusions
```

---

## SG-HVE-Accounts

Purpose:

```text
High Volume Email Accounts
```

Examples:

```text
hve-scan-whse01@company.com
hve-printer-shipping01@company.com
```

Used By:

```text
CA-HVE-ServiceAccounts
Conditional Access Exclusions
```

---

## SG-Service-Accounts

Purpose:

```text
Application and Service Identities
```

Examples:

```text
svc-appintegration
svc-monitoring
svc-backup
```

Used By:

```text
Conditional Access Exclusions
Service Account Management
```

---

# SSPR Assignment Model

## Standard

SSPR should be assigned using an inclusion model.

### Configuration

```text
Selected
```

### Target Group

```text
SG-Human-Users
```

### Do Not Scope

```text
Break Glass Accounts
Teams Rooms Accounts
HVE Accounts
Service Accounts
```

These accounts should remain outside the SSPR scope by omission from the assigned group.

---

## Rationale

Using an inclusion model:

- Reduces accidental registration of service accounts
- Simplifies administration
- Aligns with least privilege principles
- Prevents unsupported account types from entering registration workflows

---

# MFA Registration Campaign Assignment Model

## Standard

Registration campaigns should target only human users.

### Target Group

```text
SG-Human-Users
```

### Excluded Account Types

```text
Break Glass Accounts
Teams Rooms Accounts
HVE Accounts
Service Accounts
```

---

## Success Criteria

- 100% human user registration
- 0 service accounts registered
- 0 Teams Rooms accounts registered
- 0 HVE accounts registered
- 0 Break Glass accounts registered

---

# Conditional Access Group Mapping

| Policy | Assigned Group |
|----------|----------|
| CA-Require-MFA-AllUsers | SG-Human-Users |
| CA-Admin-Protection | SG-Administrators |
| CA-TeamsRooms | SG-TeamsRooms-Accounts |
| CA-HVE-ServiceAccounts | SG-HVE-Accounts |

---

# Identity Governance Summary

```text
Human Users
    │
    ├─ SG-Human-Users
    │    ├─ SSPR
    │    ├─ MFA Registration
    │    └─ CA-Require-MFA-AllUsers
    │
    └─ SG-Administrators
         └─ CA-Admin-Protection

Service Accounts
    ├─ SG-BreakGlass-Accounts
    ├─ SG-TeamsRooms-Accounts
    ├─ SG-HVE-Accounts
    └─ SG-Service-Accounts

Excluded From:
    ├─ SSPR
    ├─ MFA Registration
    └─ Human MFA Policies
```

---

# Conditional Access Architecture

## Policy 1

### CA-Require-MFA-AllUsers

Purpose:

```text
Baseline MFA Enforcement
```

Users:

```text
All Human Users
```

Excluded:

```text
Break Glass Accounts
Teams Rooms Accounts
HVE Accounts
Service Accounts
```

Applications:

```text
All Cloud Apps
```

Grant Controls:

```text
Require MFA
```

---

## Policy 2

### CA-Admin-Protection

Purpose:

```text
Protect Privileged Access
```

Users:

```text
Administrative Roles
```

Grant Controls:

```text
Require MFA
Require Compliant Device
```

Included Roles:

```text
Global Administrator
Privileged Role Administrator
Intune Administrator
Exchange Administrator
Teams Administrator
```

---

## Policy 3

### CA-Managed-Windows-Devices

Purpose:

```text
Protect Corporate Devices
```

Applications:

```text
Exchange Online
SharePoint Online
OneDrive
Microsoft Teams
```

Conditions:

```text
Windows Devices
```

Grant Controls:

```text
Require Device To Be Marked Compliant
```

Applies To:

```text
Corporate PCs
Corporate Laptops
Warehouse Shared PCs
```

---

## Policy 4

### CA-Mobile-BYOD

Purpose:

```text
Permit Secure Access From Personal Devices
```

Conditions:

```text
iOS
Android
```

Grant Controls:

```text
Require MFA
Require App Protection Policy
```

---

## Policy 5

### CA-Unmanaged-Browser-Access

Purpose:

```text
Restrict Access From Personal Computers
```

Conditions:

```text
Browser Access
Unmanaged Devices
```

Grant Controls:

```text
Require MFA
```

Optional Session Controls:

```text
Block Downloads
Restricted Web Access
```

---

## Policy 6

### CA-Block-Legacy-Authentication

Purpose:

```text
Eliminate Legacy Authentication
```

Users:

```text
All Users
```

Excluded:

```text
Break Glass Accounts
```

Client Applications:

```text
Legacy Authentication Clients
```

Grant Controls:

```text
Block Access
```

---

## Policy 7

### CA-TeamsRooms

Purpose:

```text
Secure Teams Rooms Resource Accounts
```

Users:

```text
SG-TeamsRooms-Accounts
```

Requirements:

```text
No Interactive MFA
Dedicated Conditional Access Policy
```

---

## Policy 8

### CA-HVE-ServiceAccounts

Purpose:

```text
Secure HVE and Device Email Accounts
```

Users:

```text
SG-HVE-Accounts
```

Requirements:

```text
Strong Credential Controls
Dedicated Conditional Access Policy
```

---

# App Protection Policy Standard

## Purpose

Protect company data on personal devices without requiring full device management.

---

## Supported Applications

```text
Outlook
Teams
OneDrive
Word
Excel
PowerPoint
Edge
```

---

## Required Controls

### Authentication

```text
Require App PIN
Require Biometrics
```

---

### Data Protection

```text
Encrypt Corporate Data
Block Save To Personal Storage
Block Copy/Paste To Unmanaged Apps
```

---

### Data Removal

```text
Selective Wipe Enabled
```

---

# Legacy Authentication

## Standard

```text
Blocked
```

Protocols include:

```text
POP
IMAP
Legacy Office Clients
Legacy SMTP Authentication where applicable
```

---

# Success Criteria

## Human Users

- MFA Enforced
- Registered for MFA
- Registered for SSPR

---

## Administrative Users

- MFA Enforced
- Compliant Device Required

---

## Corporate Devices

- Compliant Device Required

---

## BYOD Mobile Devices

- MFA Required
- App Protection Policy Required

---

## Teams Rooms

- Dedicated Policy Operational

---

## HVE Accounts

- Dedicated Policy Operational

---

## Emergency Access

- Break Glass Accounts Configured
- Break Glass Accounts Tested

---

## Security

- Legacy Authentication Blocked

---

# Target State Summary

```text
Security Defaults Disabled

Authentication Methods
├─ Microsoft Authenticator
├─ FIDO2
├─ Temporary Access Pass
└─ Windows Hello for Business

SSPR Enabled

Conditional Access
├─ CA-Require-MFA-AllUsers
├─ CA-Admin-Protection
├─ CA-Managed-Windows-Devices
├─ CA-Mobile-BYOD
├─ CA-Unmanaged-Browser-Access
├─ CA-Block-Legacy-Authentication
├─ CA-TeamsRooms
└─ CA-HVE-ServiceAccounts

App Protection Policies Enabled

Legacy Authentication Blocked
```