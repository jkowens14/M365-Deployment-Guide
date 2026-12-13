---
title: Volume 4 - Collaboration Services
version: 1.0
document_type: Implementation Guide
architecture_type: Greenfield Microsoft 365 Deployment
licensing: Microsoft 365 Business Premium
---

# Volume 4 - Collaboration Services

## Overview

This guide provides implementation procedures for:

- Exchange Online
- SharePoint Online
- OneDrive for Business
- Microsoft Teams
- Microsoft Teams Governance
- Teams Rooms Basic
- Collaboration Policies
- External Sharing

## Prerequisites

- Volume 1 Complete
- Volume 2 Complete
- Volume 3 Complete
- Microsoft 365 Business Premium Assigned
- Intune Operational
- Device Compliance Operational

## Exit Criteria

Before proceeding to Volume 5:

- Exchange Online configured
- SharePoint architecture deployed
- OneDrive configured
- Teams governance implemented
- Teams Rooms Basic operational
- Collaboration policies documented
- Pilot collaboration validation completed

---

# Section 1 - Exchange Online

## Task 1.1 Verify Mail Flow

### Objective

Validate Exchange Online mail functionality.

### Procedure

Navigate:

```text
Exchange Admin Center
> Mail Flow
```

Verify:

```text
Accepted Domains
Connectors
Mail Flow Rules
```

Send test messages:

- Internal to Internal
- Internal to External
- External to Internal

### Validation

- [ ] Internal mail delivery successful
- [ ] External mail delivery successful
- [ ] Mail flow healthy

---

## Task 1.2 Create Shared Mailboxes

### Objective

Create departmental mailboxes.

### Procedure

Navigate:

```text
Exchange Admin Center
> Recipients
> Shared
```

Create:

```text
warehouse@
shipping@
hr@
finance@
operations@
```

Assign owners and members.

### Validation

- [ ] Shared mailbox accessible
- [ ] Mail delivery successful

---

## Task 1.3 Create Resource Mailboxes

### Procedure

Navigate:

```text
Exchange Admin Center
> Recipients
> Resources
```

Create:

```text
ConfRoom1
ConfRoom2
TrainingRoom
```

Configure:

```text
Auto Accept Meetings
```

### Validation

- [ ] Room reservations function

---

## Task 1.4 Configure Mailbox Policies

### Procedure

Review:

```text
Mailbox Sizes
Retention Policies
Litigation Hold Requirements
```

Document standards.

### Validation

- [ ] Standards documented

---

# Section 2 - SharePoint Online Architecture

## Task 2.1 Create Site Collections

### Objective

Deploy collaboration structure.

### Procedure

Navigate:

```text
SharePoint Admin Center
> Sites
> Active Sites
> Create Site
```

Create:

```text
Operations
Warehouse
HR
Finance
Leadership
```

Site Type:

```text
Team Site
```

### Validation

- [ ] Sites accessible

---

## Task 2.2 Configure Site Ownership

### Procedure

Configure:

```text
Owners
Members
Visitors
```

Avoid ad hoc permissions.

### Validation

- [ ] Access model functioning

---

## Task 2.3 Create Document Libraries

### Example Libraries

Operations:

```text
Procedures
Training
Operations Documents
```

Warehouse:

```text
Inventory
Shipping
Receiving
```

### Validation

- [ ] Libraries available

---

## Task 2.4 Configure External Sharing

### Procedure

Navigate:

```text
SharePoint Admin Center
> Policies
> Sharing
```

Recommended:

```text
Existing Guests Only
```

### Validation

- [ ] External sharing functions

---

# Section 3 - OneDrive for Business

## Task 3.1 Verify OneDrive Provisioning

### Procedure

Navigate:

```text
Microsoft 365 Admin Center
> Active Users
```

Verify OneDrive creation.

### Validation

- [ ] OneDrive accessible

---

## Task 3.2 Configure OneDrive Policies

### Procedure

Navigate:

```text
SharePoint Admin Center
> Policies
> OneDrive
```

Configure:

```text
File Sync
Known Folder Move
Sharing Controls
```

### Validation

- [ ] Policies applied

---

## Task 3.3 Configure Known Folder Move

### Office Devices

Enable:

```text
Desktop
Documents
Pictures
```

### Warehouse Shared Devices

Do Not Enable

Reason:

```text
Profile simplicity
Reduced synchronization load
Faster logon performance
```

### Validation

- [ ] Office users synced
- [ ] Warehouse devices excluded

---

# Section 4 - Microsoft Teams Foundation

## Task 4.1 Configure Teams Org Settings

### Procedure

Navigate:

```text
Teams Admin Center
> Org-Wide Settings
```

Configure:

```text
Teams Creation
Guest Access
External Access
```

### Validation

- [ ] Settings applied

---

## Task 4.2 Configure Teams Meeting Policies

### Procedure

Navigate:

```text
Teams Admin Center
> Meetings
> Meeting Policies
```

Review:

```text
Recording
Screen Sharing
Lobby
Guest Participation
```

### Validation

- [ ] Policy operational

---

## Task 4.3 Configure Teams Messaging Policies

### Procedure

Navigate:

```text
Teams Admin Center
> Messaging Policies
```

Review:

```text
Edit Messages
Delete Messages
Chat Settings
```

### Validation

- [ ] Messaging policy active

---

# Section 5 - Teams Structure

## Task 5.1 Create Department Teams

### Create Teams

```text
Operations
Warehouse
HR
Finance
Leadership
```

### Channels

Operations:

```text
General
Scheduling
Projects
```

Warehouse:

```text
General
Receiving
Shipping
Inventory
```

### Validation

- [ ] Teams functional

---

## Task 5.2 Configure Team Owners

### Procedure

Assign:

```text
Department Managers
```

as Team Owners.

### Validation

- [ ] Ownership assigned

---

# Section 6 - Teams Governance

## Task 6.1 Define Team Creation Standards

### Standard

```text
Department
Location
Function
```

Examples:

```text
Warehouse
Operations
Leadership
```

### Validation

- [ ] Standard documented

---

## Task 6.2 Configure Guest Access

### Procedure

Navigate:

```text
Teams Admin Center
> Guest Access
```

Enable if required.

Configure:

```text
Restricted Guest Permissions
```

### Validation

- [ ] Guests operate correctly

---

## Task 6.3 Configure External Access

### Procedure

Navigate:

```text
Teams Admin Center
> External Access
```

Allow:

```text
Approved Domains
```

### Validation

- [ ] Federation functioning

---

# Section 7 - Teams Rooms Basic

## Task 7.1 Create Teams Room Accounts

### Procedure

Create user accounts:

```text
confroom1@
confroom2@
trainingroom@
```

Assign room mailboxes.

### Validation

- [ ] Accounts created

---

## Task 7.2 Assign Teams Rooms Basic Licenses

### Procedure

Navigate:

```text
Microsoft 365 Admin Center
> Users
> Active Users
```

Assign:

```text
Microsoft Teams Rooms Basic
```

### Validation

- [ ] License activated

---

## Task 7.3 Configure Room Mailboxes

### Procedure

Navigate:

```text
Exchange Admin Center
> Resources
```

Configure:

```text
Auto-Accept Meetings
Meeting Duration Limits
Scheduling Policies
```

### Validation

- [ ] Scheduling functions

---

## Task 7.4 Configure Teams Room Devices

### Procedure

Sign into:

```text
Teams Rooms Console
```

Using:

```text
Resource Account Credentials
```

Verify:

```text
Calendar Sync
Teams Sign-In
Device Registration
```

### Validation

- [ ] Device online
- [ ] Device healthy

---

## Task 7.5 Configure Vendor Management

### Examples

```text
Logitech Sync
Poly Lens
Neat Pulse
Yealink Device Management
```

### Validation

- [ ] Device visible in vendor portal

---

# Section 8 - Collaboration Security

## Task 8.1 Review Sharing Settings

### Review

```text
Teams Guest Access
SharePoint Sharing
OneDrive Sharing
```

### Validation

- [ ] Settings approved

---

## Task 8.2 Configure Sensitivity Labels (Optional)

### Procedure

Navigate:

```text
Microsoft Purview
> Information Protection
```

Create:

```text
Public
Internal
Confidential
```

### Validation

- [ ] Labels available

---

# Section 9 - Collaboration Validation

## Task 9.1 Teams Validation

### Validate

- [ ] Chat
- [ ] Meetings
- [ ] Calls
- [ ] Screen Sharing

---

## Task 9.2 SharePoint Validation

### Validate

- [ ] Site access
- [ ] File uploads
- [ ] Permissions

---

## Task 9.3 OneDrive Validation

### Validate

- [ ] Sync
- [ ] Sharing
- [ ] Recovery

---

## Task 9.4 Teams Rooms Validation

### Validate

- [ ] Meeting join
- [ ] Calendar
- [ ] Content sharing
- [ ] Audio
- [ ] Video

---

# Section 10 - Acceptance Criteria

## Exchange Online

- [ ] Mail flow operational
- [ ] Shared mailboxes created
- [ ] Room mailboxes created

## SharePoint

- [ ] Site collections deployed
- [ ] Permissions configured
- [ ] Sharing configured

## OneDrive

- [ ] Provisioning complete
- [ ] KFM configured
- [ ] Shared devices excluded

## Teams

- [ ] Teams operational
- [ ] Governance documented
- [ ] Meeting policies configured

## Teams Rooms

- [ ] Rooms licensed
- [ ] Devices operational
- [ ] Scheduling operational

---

# Deliverables

- [ ] Exchange Online Configuration Complete
- [ ] SharePoint Online Configuration Complete
- [ ] OneDrive Configuration Complete
- [ ] Teams Deployment Complete
- [ ] Teams Governance Complete
- [ ] Teams Rooms Basic Deployment Complete
- [ ] Collaboration Validation Complete

# Ready For Volume 5

After approval of all acceptance criteria, proceed to:

```text
Volume 5 - Operations and Production Readiness
```

Including:

- Pilot Execution
- Production Rollout
- Operational Runbooks
- Monitoring
- Service Management
- Support Model
- Backup & Recovery Considerations
- Project Closure