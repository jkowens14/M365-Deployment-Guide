# Microsoft 365 Tenant Audit Checklist
## Brownfield Assessment & Remediation Framework

**Version:** 1.0  
**Purpose:** Comprehensive M365 Tenant Health Assessment  
**Assessment Type:** Brownfield / Existing Production Tenant  
**Outcome:** Current State Assessment, Gap Analysis, and Remediation Roadmap

---

# Assessment Scoring

Use the [Tenant Health Scorecard](Tenant-Health-Scorecard.md) rubric to score applicable controls and calculate coverage. Checklist boxes record review progress only; they are not scores. Evidence that is unavailable is Not assessed, not a pass. Use the bands below only after the scorecard formula has been applied.

| Score | Rating |
|---------|---------|
| 90-100 | Excellent |
| 80-89 | Good |
| 70-79 | Fair |
| 60-69 | Poor |
| <60 | Critical |

---

# 1. Tenant Foundation

## Tenant Information

### Verify

- [ ] Tenant Name Documented
- [ ] Tenant ID Documented
- [ ] Primary Domain Documented
- [ ] Additional Domains Documented
- [ ] Tenant Region Documented

### Notes

```text
Tenant Name:

Tenant ID:

Primary Domain:

Additional Domains:
```

---

# 2. Licensing Review

## Microsoft 365 Licensing

### Inventory

- [ ] Business Premium Licenses
- [ ] E3 Licenses
- [ ] E5 Licenses
- [ ] F3 Licenses
- [ ] Teams Rooms Licenses
- [ ] Azure Subscriptions

### Findings

- [ ] Unassigned licenses identified
- [ ] Overlicensed users identified
- [ ] Underlicensed users identified
- [ ] License optimization opportunities identified

### Risk Rating

```text
Low
Medium
High
```

---

# 3. Identity & Entra ID

## User Accounts

### Review

- [ ] Total User Count
- [ ] Enabled Users
- [ ] Disabled Users
- [ ] Guest Users
- [ ] Service Accounts
- [ ] Shared Accounts

### Findings

- [ ] Shared accounts identified
- [ ] Stale accounts identified
- [ ] Disabled accounts cleaned up
- [ ] Service accounts documented

---

## Administrative Accounts

### Review

- [ ] Global Administrators
- [ ] Privileged Role Administrators
- [ ] Intune Administrators
- [ ] Exchange Administrators
- [ ] Teams Administrators

### Findings

- [ ] Admins use separate admin accounts
- [ ] No excessive Global Admin assignments
- [ ] Administrative accounts documented

---

## Break Glass Accounts

### Verify

- [ ] Break Glass Account 1 Exists
- [ ] Break Glass Account 2 Exists
- [ ] Global Administrator Assigned
- [ ] Conditional Access exclusions limited to emergency access requirements
- [ ] Password secured
- [ ] Monitoring configured

---

## Authentication Methods

### Review

- [ ] Microsoft Authenticator Enabled
- [ ] FIDO2 Enabled
- [ ] Temporary Access Pass Enabled
- [ ] SMS Authentication
- [ ] Voice Authentication

### Findings

- [ ] Weak authentication methods identified
- [ ] Authentication policy documented

---

## MFA

### Verify

- [ ] MFA Registration Percentage
- [ ] MFA Enforcement Percentage
- [ ] Admin MFA Enforcement
- [ ] Guest MFA Controls

### Target

```text
100%
```

### Score

```text
____ / 10
```

---

## SSPR

### Verify

- [ ] Enabled
- [ ] Users Included
- [ ] Notifications Enabled
- [ ] Registration Complete

---

# 4. Conditional Access

## Policy Inventory

### Review

- [ ] All policies documented
- [ ] Policy owners documented
- [ ] Report-only policies reviewed
- [ ] Disabled policies reviewed

---

## Security Controls

### Verify

- [ ] Require MFA
- [ ] Block Legacy Authentication
- [ ] Require Compliant Device
- [ ] Admin Protection Policy
- [ ] Risk-Based Policies

### Findings

- [ ] Missing policies documented
- [ ] Misconfigured policies documented

---

## Legacy Authentication

### Verify

- [ ] Legacy Authentication Blocked
- [ ] POP Disabled
- [ ] IMAP Disabled
- [ ] Basic Authentication Eliminated

---

# 5. Intune

## Device Inventory

### Document

- [ ] Total Devices
- [ ] Windows Devices
- [ ] iOS Devices
- [ ] Android Devices
- [ ] macOS Devices

### Findings

- [ ] Unmanaged devices identified

---

## Device Join State

### Verify

- [ ] Entra Joined Devices
- [ ] Hybrid Joined Devices
- [ ] Registered Devices

### Findings

- [ ] Hybrid devices documented
- [ ] Entra migration requirements documented

---

## Device Compliance

### Verify

- [ ] Compliance Policies Exist
- [ ] Compliance Reporting Operational
- [ ] Compliance Percentage

### Findings

- [ ] Non-compliant devices documented

---

## Device Configuration

### Verify

- [ ] Configuration Profiles Present
- [ ] Profile Assignments Valid
- [ ] Settings Conflicts Identified

---

# 6. Windows Autopilot

## Verify

- [ ] Autopilot Enabled
- [ ] Hardware Hashes Imported
- [ ] Deployment Profiles Created
- [ ] Naming Standards Implemented

### Findings

- [ ] Devices not registered
- [ ] Manual provisioning processes

---

# 7. Shared Devices

## Shared PC Review

### Verify

- [ ] Shared Device Inventory
- [ ] Shared PC Mode Configured
- [ ] Shared Accounts in Use

### Findings

- [ ] Shared credentials identified
- [ ] User accountability issues identified

---

# 8. Device Security

## BitLocker

### Verify

- [ ] BitLocker Policy Exists
- [ ] Recovery Keys Escrowed
- [ ] Encryption Coverage %

### Target

```text
100%
```

---

## Defender

### Verify

- [ ] Defender Enabled
- [ ] Defender Reporting
- [ ] Tamper Protection
- [ ] EDR Enabled

---

## Security Baselines

### Verify

- [ ] Windows Baseline
- [ ] Defender Baseline
- [ ] Edge Baseline

---

# 9. Microsoft Defender

## Secure Score

### Document

```text
Current Score:
```

### Review

- [ ] Top 10 recommendations documented

---

## Vulnerability Management

### Verify

- [ ] Exposure Score
- [ ] Device Exposure
- [ ] Critical Vulnerabilities

---

## Attack Surface Reduction

### Review

- [ ] Macros Protected
- [ ] Credential Theft Controls
- [ ] Script Controls

---

# 10. Exchange Online

## Domain Security

### Verify

- [ ] SPF
- [ ] DKIM
- [ ] DMARC

### Findings

- [ ] Missing DNS controls documented

---

## Mail Flow

### Review

- [ ] Connectors
- [ ] Transport Rules
- [ ] Accepted Domains

---

## Threat Protection

### Verify

- [ ] Safe Links
- [ ] Safe Attachments
- [ ] Anti-Phishing
- [ ] Anti-Malware

---

## Mailboxes

### Review

- [ ] Shared Mailboxes
- [ ] Resource Mailboxes
- [ ] Excessive Permissions

---

# 11. SharePoint Online

## Site Inventory

### Document

- [ ] Site Count
- [ ] Storage Usage
- [ ] Inactive Sites

---

## Sharing

### Verify

- [ ] External Sharing Settings
- [ ] Anonymous Sharing
- [ ] Guest Access Controls

---

## Governance

### Review

- [ ] Site Owners
- [ ] Orphaned Sites
- [ ] Permission Sprawl

---

# 12. OneDrive

## Configuration

### Verify

- [ ] OneDrive Enabled
- [ ] KFM Deployed
- [ ] Sync Policies Configured

---

## Storage

### Review

- [ ] Storage Consumption
- [ ] Inactive Accounts

---

# 13. Microsoft Teams

## Teams Inventory

### Review

- [ ] Team Count
- [ ] Private Team Count
- [ ] Inactive Teams

---

## Governance

### Verify

- [ ] Naming Convention
- [ ] Guest Policies
- [ ] External Access

---

## Teams Policies

### Review

- [ ] Meeting Policies
- [ ] Messaging Policies
- [ ] App Policies

---

# 14. Teams Rooms

## Rooms Inventory

### Verify

- [ ] Resource Accounts
- [ ] Room Mailboxes
- [ ] Licensing

---

## Operations

### Verify

- [ ] Teams Admin Center Visibility
- [ ] Vendor Portal Access

---

# 15. Guest Access

## Review

- [ ] Guest User Count
- [ ] Dormant Guests
- [ ] Guest MFA Requirement

### Findings

- [ ] Dormant guests identified
- [ ] Guests requiring removal identified

---

# 16. Azure

## Subscription Review

### Verify

- [ ] Active Subscriptions
- [ ] Resource Groups
- [ ] Virtual Machines
- [ ] Storage Accounts

### Findings

- [ ] Unused resources documented
- [ ] Cost optimization opportunities documented

---

# 17. Monitoring & Operations

## Monitoring

### Verify

- [ ] Service Health Reviewed
- [ ] Alerting Configured
- [ ] Security Notifications Configured

---

## Documentation

### Verify

- [ ] Architecture Documentation
- [ ] Runbooks
- [ ] Administrative Procedures

---

# 18. Risk Register

## Critical Findings

### Identity

- [ ] Findings documented

### Device Security

- [ ] Findings documented

### Exchange Security

- [ ] Findings documented

### Teams Governance

- [ ] Findings documented

### SharePoint Governance

- [ ] Findings documented

---

# 19. Gap Analysis

## Current State vs Target State

| Area | Current | Target | Gap | Priority |
|--------|--------|--------|--------|--------|
| MFA | | 100% | | |
| Compliance | | 100% | | |
| BitLocker | | 100% | | |
| Defender | | 100% | | |
| Autopilot | | Standardized | | |

---

# 20. Remediation Plan

## Phase 1 - Critical Security

- [ ] MFA
- [ ] Break Glass
- [ ] Legacy Auth
- [ ] Conditional Access

## Phase 2 - Device Security

- [ ] Intune Enrollment
- [ ] Compliance
- [ ] BitLocker
- [ ] Defender

## Phase 3 - Messaging Security

- [ ] SPF
- [ ] DKIM
- [ ] DMARC
- [ ] Mail Protection

## Phase 4 - Governance

- [ ] Teams Cleanup
- [ ] SharePoint Cleanup
- [ ] Guest Review

## Phase 5 - Operations

- [ ] Monitoring
- [ ] Runbooks
- [ ] Documentation

---

# Final Tenant Health Score

| Category | Score |
|-----------|--------|
| Identity | |
| Conditional Access | |
| Device Management | |
| Defender | |
| Exchange | |
| SharePoint | |
| Teams | |
| Operations | |

**Overall Score:** _____ / 100

**Assessment Date:** __________

**Assessed By:** __________

**Risk Rating:**

- [ ] Excellent
- [ ] Good
- [ ] Fair
- [ ] Poor
- [ ] Critical