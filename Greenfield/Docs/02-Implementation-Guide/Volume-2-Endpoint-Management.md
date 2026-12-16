---
title: Volume 2 - Endpoint Management
version: 1.0
document_type: Implementation Guide
architecture_type: Greenfield Microsoft 365 Deployment
licensing: Microsoft 365 Business Premium
---

# Volume 2 - Endpoint Management

## Overview

This guide provides implementation procedures for:

- Microsoft Intune Foundation
- Device Enrollment
- Device Categories
- Compliance Policies
- Configuration Profiles
- Security Baselines
- Windows Autopilot
- Shared Warehouse Device Configuration
- Update Management

## Prerequisites

- Volume 1 Complete
- Microsoft Entra ID Operational
- Volume 1 MFA and legacy-authentication Conditional Access policies enforced for the approved production scope; device-compliance policies may remain report-only pending this volume
- Dynamic Groups Created
- Administrative Accounts Created

## Exit Criteria

Before proceeding to Volume 3:

- Intune configured
- Device enrollment operational
- Compliance policies deployed
- Security baselines deployed
- Autopilot operational
- Shared PC Mode validated
- Update rings configured

---

# Section 1 - Intune Foundation

## Task 1.1 Verify Intune Licensing

### Objective

Confirm all users have the required licenses.

### Procedure

1. Navigate to:

   ```text
   Microsoft 365 Admin Center
   > Users
   > Active Users
   ```

2. Select a user.

3. Verify assigned license:

   ```text
   Microsoft 365 Business Premium
   ```

### Validation

- [ ] Sample users licensed
- [ ] Intune service available

---

## Task 1.2 Configure MDM Authority

### Objective

Verify Intune is the active MDM platform.

### Procedure

1. Navigate to:

   ```text
   Intune Admin Center
   ```

2. Verify tenant status.

### Validation

- [ ] Intune accessible
- [ ] Tenant active

---

## Task 1.3 Enable Automatic Enrollment

### Procedure

Navigate:

```text
Entra Admin Center
> Mobility (MDM and MAM)
> Microsoft Intune
```

Configure:

```text
MDM User Scope:
All
```

Save changes.

### Validation

- [ ] MDM enrollment enabled

---

# Section 2 - Device Categories

## Task 2.1 Create Device Categories

### Procedure

Navigate:

```text
Intune Admin Center
> Devices
> Device Categories
```

Create:

```text
Office Workstation
Warehouse Shared
Warehouse Fixed
IT Device
Executive Device
```

### Validation

- [ ] Categories available

---

# Section 3 - Device Enrollment Restrictions

## Task 3.1 Configure Enrollment Restrictions

### Procedure

Navigate:

```text
Intune Admin Center
> Devices
> Enrollment Restrictions
```

Review:

```text
Windows:
Allowed
iOS:
As required
Android:
As required
macOS:
Optional
```

### Validation

- [ ] Restrictions documented

---

# Section 4 - Compliance Policies

## Task 4.1 Create Windows Compliance Policy

### Objective

Define the minimum security requirements for all devices.

### Procedure

Navigate:

```text
Intune Admin Center
> Devices
> Compliance Policies
> Create Policy
```

Platform:

```text
Windows 10 and Later
```

Configure:

```text
Require BitLocker = True
Require Secure Boot = True
Require Firewall = True
Require Antivirus = True
Require Defender = True
```

Assign to:

```text
All Managed Devices
```

### Validation

- [ ] Policy deployed
- [ ] Devices reporting status

---

## Task 4.2 Configure Compliance Actions

### Procedure

Configure:

```text
Mark Device Noncompliant:
Immediately
```

Add notifications if desired.

### Validation

- [ ] Non-compliance detected

---

## Task 4.3 Complete the Conditional Access device-policy handoff

1. Assign and verify suitable Intune compliance policies for every platform in the approved pilot, including administrator workstations and applicable shared devices. Confirm representative devices report compliant and that noncompliant devices are identified.
2. With the identity and device owners, review the report-only results and exceptions for `CA-Require-Compliant-Device` and `CA-Admin-Protection` in [Volume 1, Section 9](Volume-1-Foundation-and-Identity.md#section-9---conditional-access). Test enrollment, sign-in, application dependencies, guests, shared devices, and emergency access as described there.
3. Enable each policy for its approved pilot, verify the expected allow and deny outcomes, then expand to the approved production scope. Keep policies in report-only if the prerequisites or exception controls are not ready.

### Validation

- [ ] Device and administrator policies are enforced for the approved production scope, or the outstanding dependency and risk are recorded.
- [ ] A compliant device is allowed, a noncompliant device is blocked, and emergency access remains functional.

---

# Section 5 - Configuration Profiles

## Task 5.1 Create Device Configuration Profile

### Procedure

Navigate:

```text
Devices
> Configuration Profiles
> Create Profile
```

Platform:

```text
Windows 10 and Later
```

Profile Type:

```text
Settings Catalog
```

Name:

```text
CFG-Windows-Standard
```

### Validation

- [ ] Profile created

---

## Task 5.2 Configure Microsoft Edge

### Settings

Configure:

```text
Homepage
Corporate Favorites
Sign-In Enabled
Sync Enabled
```

### Validation

- [ ] Settings applied

---

## Task 5.3 Configure Windows Lock Screen

### Settings

```text
Corporate Wallpaper
Corporate Lock Screen
```

### Validation

- [ ] Branding visible

---

# Section 6 - BitLocker Configuration

## Task 6.1 Create BitLocker Policy

### Procedure

Navigate:

```text
Endpoint Security
> Disk Encryption
```

Create Policy:

```text
Windows BitLocker
```

Configure:

```text
Silent Encryption
AES 256
Store Recovery Keys in Entra
```

Assign:

```text
All Managed Devices
```

### Validation

- [ ] Device encrypted
- [ ] Recovery key stored

---

# Section 7 - Microsoft Defender Configuration

## Task 7.1 Enable Defender Antivirus

### Procedure

Navigate:

```text
Endpoint Security
> Antivirus
```

Create:

```text
Defender Antivirus Policy
```

Enable:

```text
Real-Time Protection
Cloud Protection
Automatic Sample Submission
```

### Validation

- [ ] Defender healthy

---

## Task 7.2 Enable Firewall

### Procedure

Navigate:

```text
Endpoint Security
> Firewall
```

Enable:

```text
Domain Network
Private Network
Public Network
```

### Validation

- [ ] Firewall active

---

# Section 8 - Security Baselines

## Task 8.1 Deploy Windows Security Baseline

### Procedure

Navigate:

```text
Endpoint Security
> Security Baselines
```

Select:

```text
Windows Security Baseline
```

Create profile.

Assign:

```text
All Managed Devices
```

### Validation

- [ ] Baseline applied

---

## Task 8.2 Deploy Edge Baseline

### Procedure

Select:

```text
Microsoft Edge Security Baseline
```

Assign:

```text
All Managed Devices
```

### Validation

- [ ] Edge baseline active

---

# Section 9 - Windows Update Rings

## Task 9.1 Create Pilot Ring

### Ring Name

```text
UpdateRing-Pilot
```

### Configuration

```text
Feature Updates:
0 Days

Quality Updates:
0 Days
```

Assign:

```text
IT Department
```

### Validation

- [ ] Pilot updates received

---

## Task 9.2 Create Production Ring

### Ring Name

```text
UpdateRing-Production
```

### Configuration

```text
Feature Updates:
14 Days

Quality Updates:
7 Days
```

Assign:

```text
Production Devices
```

### Validation

- [ ] Production ring operational

---

# Section 10 - Windows Autopilot

## Task 10.1 Import Hardware Hashes

### Procedure

Collect device hashes using:

```powershell
Get-WindowsAutopilotInfo.ps1
```

Upload to:

```text
Intune Admin Center
> Devices
> Windows Autopilot Devices
```

### Validation

- [ ] Devices visible

---

## Task 10.2 Create Office Deployment Profile

### Configuration

```text
Join Type:
Microsoft Entra Joined

Deployment Mode:
User Driven
```

Naming Template:

```text
OFF-%SERIAL%
```

Assign:

```text
Office Devices
```

### Validation

- [ ] Device provisions successfully

---

## Task 10.3 Create Warehouse Deployment Profile

### Configuration

```text
Join Type:
Microsoft Entra Joined

Deployment Mode:
User Driven
```

Naming Template:

```text
WHS-%SERIAL%
```

Assign:

```text
Warehouse Devices
```

### Validation

- [ ] Warehouse deployment successful

---

# Section 11 - Shared Warehouse Device Architecture

## Task 11.1 Create Shared PC Configuration Profile

### Procedure

Navigate:

```text
Devices
> Configuration Profiles
```

Profile Type:

```text
Settings Catalog
```

Name:

```text
CFG-Warehouse-SharedPC
```

### Validation

- [ ] Profile created

---

## Task 11.2 Enable Shared PC Mode

### Settings

Configure:

```text
Shared PC Mode = Enabled
Guest Account = Disabled
Account Management = Enabled
```

### Validation

- [ ] Shared PC Mode active

---

## Task 11.3 Configure Profile Cleanup

### Settings

Configure:

```text
Storage Sense = Enabled
Account Cleanup = Enabled
Disk Cleanup = Enabled
```

### Validation

- [ ] Old profiles removed

---

## Task 11.4 Remove Local Administrators

### Procedure

Navigate:

```text
Endpoint Security
> Account Protection
```

Configure:

```text
Local Administrators Group
```

Allow:

```text
IT Administrators Only
```

### Validation

- [ ] Users not local admins

---

# Section 12 - Application Deployment

## Task 12.1 Deploy Microsoft 365 Apps

### Procedure

Navigate:

```text
Apps
> Windows
> Add
```

Select:

```text
Microsoft 365 Apps for Windows
```

Assign:

```text
Required
```

### Validation

- [ ] Office installed

---

## Task 12.2 Deploy Teams

### Procedure

Create deployment:

```text
Microsoft Teams
```

Assign:

```text
Required
```

### Validation

- [ ] Teams launches

---

## Task 12.3 Deploy Business Applications

### Applications

- Warehouse Management System
- ERP Client
- Label Printing Software
- Scanner Software

### Validation

- [ ] Applications installed

---

# Section 13 - Endpoint Validation

## Task 13.1 Enrollment Testing

### Validation Checklist

- [ ] Device enrolled
- [ ] Intune visible
- [ ] Entra joined
- [ ] Compliance reporting

---

## Task 13.2 Security Validation

- [ ] BitLocker enabled
- [ ] Defender active
- [ ] Firewall enabled
- [ ] Compliance status healthy

---

## Task 13.3 Shared Device Validation

- [ ] User sign-in works
- [ ] User sign-out works
- [ ] Profile cleanup functional
- [ ] Applications accessible

---

# Section 14 - Acceptance Criteria

## Intune

- [ ] Enrollment operational
- [ ] Device categories configured

## Compliance

- [ ] Compliance policies active
- [ ] Conditional Access integration validated

## Security

- [ ] BitLocker deployed
- [ ] Defender deployed
- [ ] Security baselines deployed

## Autopilot

- [ ] Office devices provision correctly
- [ ] Warehouse devices provision correctly

## Shared Warehouse Devices

- [ ] Shared PC Mode operational
- [ ] No local administrator rights
- [ ] Profile cleanup functioning

---

# Deliverables

- [ ] Intune Foundation Complete
- [ ] Compliance Policies Complete
- [ ] Configuration Profiles Complete
- [ ] Security Baselines Complete
- [ ] Windows Autopilot Complete
- [ ] Shared Warehouse Device Architecture Complete
- [ ] Application Deployment Complete

# Ready For Volume 3

After approval of all acceptance criteria, proceed to:

```text
Volume 3 - Security
```

Including:

- Microsoft Defender for Business
- Attack Surface Reduction
- Vulnerability Management
- Endpoint Detection and Response
- Security Monitoring
- Incident Response Procedures
- Security Operations