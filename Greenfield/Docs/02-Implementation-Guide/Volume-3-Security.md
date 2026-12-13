---
title: Volume 3 - Security
version: 1.0
document_type: Implementation Guide
architecture_type: Greenfield Microsoft 365 Deployment
licensing: Microsoft 365 Business Premium
---

# Volume 3 - Security

## Overview

This guide provides implementation procedures for:

- Microsoft Defender for Business
- Attack Surface Reduction (ASR)
- Endpoint Detection and Response (EDR)
- Vulnerability Management
- Email Security
- Security Monitoring
- Incident Response Readiness
- Security Reporting

## Prerequisites

- Volume 1 Complete
- Volume 2 Complete
- Devices enrolled in Intune
- Users licensed with Microsoft 365 Business Premium
- Conditional Access enabled

## Exit Criteria

Before proceeding to Volume 4:

- Defender for Business deployed
- ASR rules configured
- Vulnerability management operational
- Email protection configured
- Security reporting operational
- Incident response procedures documented

---

# Section 1 - Microsoft Defender for Business Foundation

## Task 1.1 Verify Defender Licensing

### Objective

Validate Defender for Business entitlement.

### Procedure

1. Navigate to:

   ```text
   Microsoft 365 Admin Center
   > Users
   > Active Users
   ```

2. Select a licensed user.

3. Verify:

   ```text
   Microsoft 365 Business Premium
   ```

4. Confirm Defender service availability.

### Validation

- [ ] Defender service available
- [ ] Licensing confirmed

---

## Task 1.2 Verify Defender Portal Access

### Procedure

Browse to:

```text
https://security.microsoft.com
```

Confirm access using:

```text
Global Administrator
Security Administrator
```

### Validation

- [ ] Security portal accessible
- [ ] Dashboard visible

---

# Section 2 - Defender Device Onboarding

## Task 2.1 Configure Automatic Device Onboarding

### Procedure

Navigate:

```text
Intune Admin Center
> Endpoint Security
> Microsoft Defender for Endpoint
```

Enable:

```text
Connect Windows Devices
```

Configure:

```text
Defender for Endpoint Integration = Enabled
```

### Validation

- [ ] Integration enabled

---

## Task 2.2 Validate Device Registration

### Procedure

Navigate:

```text
Microsoft Defender Portal
> Assets
> Devices
```

Verify enrolled endpoints appear.

### Validation

- [ ] Device visible
- [ ] Device healthy
- [ ] Sensor active

---

# Section 3 - Microsoft Defender Antivirus

## Task 3.1 Create Antivirus Policy

### Procedure

Navigate:

```text
Intune Admin Center
> Endpoint Security
> Antivirus
```

Create:

```text
AV-Windows-Standard
```

Enable:

```text
Real-Time Protection
Cloud-Delivered Protection
Tamper Protection
Behavior Monitoring
Automatic Sample Submission
```

Assign:

```text
All Managed Devices
```

### Validation

- [ ] Antivirus active
- [ ] Cloud protection enabled

---

## Task 3.2 Configure Scheduled Scans

### Settings

```text
Quick Scan: Daily
Full Scan: Weekly
```

### Validation

- [ ] Scans executed successfully

---

# Section 4 - Attack Surface Reduction

## Task 4.1 Create ASR Policy

### Procedure

Navigate:

```text
Endpoint Security
> Attack Surface Reduction
```

Create:

```text
ASR-Standard
```

Initially:

```text
Audit Mode
```

### Validation

- [ ] Policy deployed

---

## Task 4.2 Block Office Macros from Internet

### Rule

```text
Block Office applications from creating child processes
```

### Mode

```text
Audit
```

After validation:

```text
Block
```

### Validation

- [ ] Events visible
- [ ] Applications unaffected

---

## Task 4.3 Block Credential Theft

### Rule

```text
Block credential stealing from LSASS
```

### Validation

- [ ] Rule active

---

## Task 4.4 Block Executable Content from Email

### Rule

```text
Block executable files from email and webmail
```

### Validation

- [ ] Rule active

---

## Task 4.5 Block Malicious Scripts

### Rule

```text
Block JavaScript or VBScript from launching downloaded executables
```

### Validation

- [ ] Policy functioning

---

# Section 5 - Endpoint Detection and Response

## Task 5.1 Verify EDR Status

### Procedure

Navigate:

```text
Microsoft Defender Portal
> Assets
> Devices
```

Verify:

```text
EDR Sensor Active
```

### Validation

- [ ] Sensors reporting

---

## Task 5.2 Configure Automated Investigation

### Procedure

Navigate:

```text
Microsoft Defender Portal
> Settings
> Endpoints
> Advanced Features
```

Enable:

```text
Automated Investigation
```

### Validation

- [ ] Automated response available

---

# Section 6 - Vulnerability Management

## Task 6.1 Review Exposure Score

### Procedure

Navigate:

```text
Microsoft Defender Portal
> Vulnerability Management
```

Review:

```text
Exposure Score
Secure Score
```

### Validation

- [ ] Dashboard populated

---

## Task 6.2 Create Remediation Process

### Procedure

Document:

```text
Severity Levels
Patch Timeframes
Remediation Ownership
Review Frequency
```

### Validation

- [ ] Process approved

---

# Section 7 - Email Security

## Task 7.1 Configure Safe Attachments

### Procedure

Navigate:

```text
Microsoft Defender Portal
> Email & Collaboration
> Policies & Rules
> Threat Policies
```

Enable:

```text
Safe Attachments
```

Action:

```text
Block
```

### Validation

- [ ] Safe Attachments active

---

## Task 7.2 Configure Safe Links

### Procedure

Enable:

```text
Safe Links
```

Protect:

```text
Email
Teams
Office Apps
```

### Validation

- [ ] URL rewriting active

---

## Task 7.3 Configure Anti-Phishing

### Procedure

Create:

```text
Anti-Phishing Policy
```

Enable:

```text
User Impersonation
Domain Impersonation
Mailbox Intelligence
```

### Validation

- [ ] Protection active

---

## Task 7.4 Configure Anti-Malware

### Procedure

Review default policy.

Enable:

```text
Common Attachment Filtering
Zero-Hour Auto Purge
```

### Validation

- [ ] Policy active

---

# Section 8 - Security Monitoring

## Task 8.1 Configure Alert Notifications

### Procedure

Navigate:

```text
Microsoft Defender Portal
> Settings
> Alert Notifications
```

Configure:

```text
Security Team Distribution List
```

### Validation

- [ ] Alerts received

---

## Task 8.2 Configure Daily Review Process

### Review Areas

```text
Incidents
Alerts
Exposure Score
Recommendations
```

### Validation

- [ ] Review process documented

---

# Section 9 - Incident Response Readiness

## Task 9.1 Create Incident Severity Matrix

### Severity Levels

```text
SEV1 - Critical
SEV2 - High
SEV3 - Medium
SEV4 - Low
```

### Validation

- [ ] Matrix approved

---

## Task 9.2 Create Security Incident Runbook

### Include

```text
Detection
Escalation
Containment
Eradication
Recovery
Lessons Learned
```

### Validation

- [ ] Runbook published

---

## Task 9.3 Define Escalation Contacts

### Document

```text
Primary Contact
Secondary Contact
Management Escalation
```

### Validation

- [ ] Contact list approved

---

# Section 10 - Microsoft Secure Score

## Task 10.1 Review Secure Score

### Procedure

Navigate:

```text
https://security.microsoft.com/securescore
```

Review recommendations.

### Validation

- [ ] Baseline score documented

---

## Task 10.2 Implement Priority Actions

### Focus On

- MFA
- Device Compliance
- Defender Protection
- Email Protection

### Validation

- [ ] Score improved

---

# Section 11 - Security Reporting

## Task 11.1 Create Monthly Security Review

### Review

```text
Secure Score
Exposure Score
Open Incidents
Resolved Incidents
Device Health
```

### Validation

- [ ] Report template created

---

## Task 11.2 Create Executive Security Dashboard

### Metrics

```text
Managed Devices
Protected Devices
Active Incidents
Risk Level
Secure Score
```

### Validation

- [ ] Dashboard available

---

# Section 12 - Defender Validation Testing

## Task 12.1 Malware Detection Test

### Procedure

Download:

```text
EICAR Test File
```

Verify Defender response.

### Validation

- [ ] File detected
- [ ] Alert generated

---

## Task 12.2 Safe Links Test

### Procedure

Use approved test scenarios.

Validate:

```text
URL Rewriting
Protection Actions
```

### Validation

- [ ] Safe Links operational

---

## Task 12.3 Vulnerability Reporting Test

### Procedure

Review device recommendations.

Validate:

```text
Recommendations visible
```

### Validation

- [ ] Reporting working

---

# Section 13 - Acceptance Criteria

## Defender

- [ ] Defender deployed
- [ ] Devices onboarded
- [ ] Antivirus operational

## Security Controls

- [ ] ASR rules deployed
- [ ] Tamper protection enabled
- [ ] EDR enabled

## Email Security

- [ ] Safe Links enabled
- [ ] Safe Attachments enabled
- [ ] Anti-Phishing enabled

## Operations

- [ ] Alerting configured
- [ ] Incident process documented
- [ ] Escalation process documented

## Reporting

- [ ] Secure Score reviewed
- [ ] Security reporting operational

---

# Deliverables

- [ ] Defender for Business Deployment Complete
- [ ] Vulnerability Management Complete
- [ ] Email Security Complete
- [ ] Security Monitoring Complete
- [ ] Incident Response Readiness Complete
- [ ] Security Reporting Complete

# Ready For Volume 4

After approval of all acceptance criteria, proceed to:

```text
Volume 4 - Collaboration Services
```

Including:

- Exchange Online
- SharePoint Online
- OneDrive
- Microsoft Teams
- Teams Governance
- Collaboration Architecture
- Teams Rooms Basic