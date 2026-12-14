---
title: Volume 1 - Foundation and Identity
version: 1.0
document_type: Implementation Guide
architecture_type: Greenfield Microsoft 365 Deployment
licensing: Microsoft 365 Business Premium
---

# Volume 1 - Foundation and Identity

## Overview

This guide provides the implementation procedures for:

- Tenant Foundation
- Domain Configuration
- Identity Architecture
- Administrative Access
- Authentication
- MFA
- Conditional Access
- Dynamic Groups

## Exit Criteria

Before proceeding to Volume 2:

- Tenant operational
- Domain verified
- MFA enabled
- Conditional Access deployed
- Break-glass accounts configured
- Administrative role model implemented
- Dynamic groups operational

---

# Section 1 - Tenant Creation

## Task 1.1 Create Microsoft 365 Tenant

### Objective

Create the primary Microsoft 365 tenant.

### Prerequisites

- Corporate domain name
- Global Administrator account

### Procedure

1. Browse to:

   ```text
   https://setup.microsoft.com
   ```

2. Select:

   ```text
   Create Account
   ```

3. Enter organization details.

4. Configure initial administrator account.

5. Complete tenant creation.

### Validation

- [ ] Microsoft 365 Admin Center accessible
- [ ] Entra Admin Center accessible
- [ ] Global Administrator account functional

### Rollback

Not applicable.

---

# Section 2 - Domain Configuration

## Task 2.1 Add Primary Domain

### Objective

Add and verify the corporate domain.

### Procedure

1. Navigate to:

   ```text
   Microsoft 365 Admin Center
   > Settings
   > Domains
   ```

2. Select:

   ```text
   Add Domain
   ```

3. Enter:

   ```text
   company.com
   ```

4. Add verification TXT record to public DNS.

5. Verify ownership.

### Validation

- [ ] Domain verified
- [ ] Status = Healthy

---

## Task 2.2 Configure Exchange Online DNS

### Objective

Enable mail delivery.

### DNS Records

#### MX

```text
Priority: 0
Target: tenant.mail.protection.outlook.com
```

#### SPF

```text
v=spf1 include:spf.protection.outlook.com -all
```

### Validation

- [ ] Mail flow operational
- [ ] SPF record valid

---

## Task 2.3 Configure DKIM

### Procedure

Navigate to:

```text
Microsoft Defender Portal
> Email & Collaboration
> Policies & Rules
> Threat Policies
> DKIM
```

1. Publish required CNAME records.
2. Enable DKIM.

### Validation

- [ ] DKIM enabled

---

## Task 2.4 Configure DMARC

### DNS Record

```text
Host:
_dmarc

Value:
v=DMARC1; p=quarantine; rua=mailto:dmarc@company.com
```

### Validation

- [ ] DMARC record valid

---

# Section 3 - Administrative Accounts

## Task 3.1 Create Administrative Accounts

### Objective

Separate administrative activities from daily productivity.

### Standard User Example

```text
john.smith@company.com
```

### Administrative Account Example

```text
admin-john.smith@company.com
```

### Procedure

1. Navigate:

   ```text
   Entra Admin Center
   > Users
   > New User
   ```

2. Create administrator account.

3. Assign password.

4. Require password change at first sign-in.

### Validation

- [ ] Account created
- [ ] Login successful

---

## Task 3.2 Assign Administrative Roles

### Procedure

Navigate:

```text
Entra Admin Center
> Roles & Administrators
```

Assign:

- Only the minimum roles required for the administrator's duties
- Prefer Microsoft Entra built-in roles such as Intune Administrator, Exchange Administrator, Teams Administrator, User Administrator, and Helpdesk Administrator
- Use time-bound elevation through Privileged Identity Management where licensed
- Reserve Global Administrator for break-glass and other approved emergency or setup duties

### Validation

- [ ] Roles assigned
- [ ] Privileged tasks accessible

---

# Section 4 - Break Glass Accounts

## Task 4.1 Create Emergency Access Accounts

### Accounts

```text
ga-breakglass-01
ga-breakglass-02
```

### Procedure

1. Create cloud-only users.
2. Assign the Global Administrator role only when permanent emergency access is required.
3. Generate long, unique credentials and store them in separate secured locations.
4. Configure the approved emergency authentication method.
5. Exclude break-glass accounts from Conditional Access only where required to preserve emergency access.

### Validation

- [ ] Accounts exist
- [ ] Sign-in verified
- [ ] Passwords secured
- [ ] Emergency access tested

---

## Task 4.2 Configure Monitoring

### Procedure

Navigate:

```text
Entra Admin Center
> Monitoring
> Sign-In Logs
```

Configure:

- Alerting
- Monitoring
- Documentation

### Validation

- [ ] Alerts functional

---

# Section 5 - Tenant Branding

## Task 5.1 Configure Branding

### Procedure

Navigate:

```text
Entra Admin Center
> Company Branding
```

Configure:

- Logo
- Background image
- Organization name
- Support contacts

### Validation

- [ ] Branding visible

---

# Section 6 - Authentication Methods

## Task 6.1 Configure Authentication Methods

### Procedure

Navigate:

```text
Entra Admin Center
> Protection
> Authentication Methods
```

Enable:

```text
Microsoft Authenticator
Temporary Access Pass
```

Review:

```text
SMS
Voice
FIDO2
```

### Validation

- [ ] Authenticator enabled
- [ ] TAP enabled

---

# Section 7 - Self-Service Password Reset

## Task 7.1 Enable SSPR

### Procedure

Navigate:

```text
Entra Admin Center
> Password Reset
```

Configure:

```text
Scope:
All Users

Methods Required:
2
```

### Validation

- [ ] Password reset available

---

# Section 8 - MFA Deployment

## Task 8.1 Configure Registration Campaign

### Procedure

Navigate:

```text
Authentication Methods
> Registration Campaign
```

Enable:

```text
Microsoft Authenticator Registration
```

### Validation

- [ ] Users prompted to register

---

# Section 9 - Conditional Access

## Task 9.1 Require MFA Policy

### Policy Name

```text
CA-Require-MFA-AllUsers
```

### Procedure

Navigate:

```text
Entra Admin Center
> Protection
> Conditional Access
```

Configure:

```text
Users:
All Users
```

Exclude:

```text
ga-breakglass-01
ga-breakglass-02
```

Grant:

```text
Require MFA
```

Initial Mode:

```text
Report Only
```

### Validation

- [ ] Policy functioning
- [ ] No unexpected blocks

---

## Task 9.2 Block Legacy Authentication

### Policy Name

```text
CA-Block-Legacy-Authentication
```

### Configure

```text
Client Apps:
Other Clients
```

Grant:

```text
Block Access
```

### Validation

- [ ] Legacy authentication blocked

---

## Task 9.3 Require Compliant Device

### Policy Name

```text
CA-Require-Compliant-Device
```

### Applications

- Exchange Online
- SharePoint Online
- Microsoft Teams

### Grant Control

```text
Require Device To Be Marked Compliant
```

### Validation

- [ ] Compliant devices allowed
- [ ] Non-compliant devices blocked

---

## Task 9.4 Administrative Access Protection

### Policy Name

```text
CA-Admin-Protection
```

### Users

Administrative roles

### Grant Controls

```text
Require MFA
Require Compliant Device
```

### Validation

- [ ] Admin protection active

---

# Section 10 - Dynamic Groups

## Task 10.1 Create Warehouse Users Group

### Group Name

```text
DG-Users-Warehouse
```

### Membership Type

```text
Dynamic User
```

### Rule

```text
(user.department -eq "Warehouse")
```

### Validation

- [ ] Users added automatically

---

## Task 10.2 Create Office Users Group

### Rule

```text
(user.department -eq "Office")
```

### Validation

- [ ] Membership correct

---

## Task 10.3 Create Shared Device Group

### Membership Type

```text
Dynamic Device
```

### Rule

```text
(device.deviceCategory -eq "WarehouseShared")
```

### Validation

- [ ] Devices populate automatically

---

# Section 11 - Naming Standards

## Task 11.1 Publish Naming Standards

### User Accounts

```text
firstname.lastname
```

### Office Devices

```text
OFF-PC-001
```

### Warehouse Devices

```text
WHS-PC-001
```

### Shared Devices

```text
WHS-SHR-001
```

### Teams Rooms

```text
TMR-CONF-001
```

### Validation

- [ ] Standards approved
- [ ] Standards published

---

# Section 12 - Acceptance Criteria

## Identity

- [ ] Administrative accounts created
- [ ] MFA configured
- [ ] SSPR enabled

## Security

- [ ] Conditional Access active
- [ ] Break-glass accounts operational
- [ ] Legacy authentication blocked

## Governance

- [ ] Naming standards documented
- [ ] Dynamic groups operational

## Platform

- [ ] Domain verified
- [ ] DKIM enabled
- [ ] DMARC enabled

---

# Deliverables

- [ ] Tenant Foundation Complete
- [ ] Domain Configuration Complete
- [ ] Administrative Access Model Complete
- [ ] Authentication Configuration Complete
- [ ] MFA Deployment Complete
- [ ] Conditional Access Complete
- [ ] Dynamic Group Strategy Complete

# Ready For Volume 2

After approval of all acceptance criteria, proceed to:

```text
Volume 2 - Endpoint Management
```

Including:

- Intune Configuration
- Compliance Policies
- Configuration Profiles
- Security Baselines
- Windows Autopilot
- Shared PC Mode