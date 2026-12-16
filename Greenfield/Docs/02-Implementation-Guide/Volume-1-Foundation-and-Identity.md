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

Use the [Identity and Authentication Standard](../../../Shared/Standards/Identity-and-Authentication-Standard.md) alongside this guide. Where its exception-account or policy scope conflicts with the safeguards below, document the difference and obtain architecture and security approval rather than weakening an existing control.

## Exit Criteria

Before proceeding to Volume 2:

- Tenant operational
- Domain verified
- MFA enabled
- MFA and legacy-authentication Conditional Access policies enforced for approved production scope; device-compliance policies prepared for the Volume 2 handoff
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

## Task 3.3 Create identity governance groups

Use unique accounts for individual people; do not share user accounts. Use separate privileged accounts for administrative work and dedicated identities for applications, Teams Rooms, and High Volume Email (HVE).

In **Entra ID > Groups**, create security groups and assign an owner for each:

| Group | Membership and purpose |
|---|---|
| `SG-Human-Users` | Individual employees and their separate administrative accounts; target SSPR and the registration campaign. Exclude emergency, room, HVE, and service identities. |
| `SG-Administrators` | Privileged administrative accounts for reporting, reviews, and administrators not covered by Conditional Access role targeting. |
| `SG-BreakGlass-Accounts` | The two emergency accounts, for Conditional Access exclusions and monitoring. |
| `SG-TeamsRooms-Accounts` | Dedicated Teams Rooms resource accounts. |
| `SG-HVE-Accounts` | Dedicated HVE accounts for devices and applications, if HVE is used. |
| `SG-Service-Accounts` | User-based application and service accounts, where needed. |

Use assigned membership or carefully governed dynamic rules; validate actual membership before targeting controls. Do not mix service principals or managed identities into user-account groups and assume user-scoped Conditional Access protects them. Restrict group membership changes, review membership and privileged assignments regularly, and update them during onboarding, role changes, and offboarding. Do not rely on `SG-Human-Users` alone for guest or newly created account MFA coverage; Task 9.1 retains **All users** with narrowly approved exceptions.

### Validation

- [ ] Group owners and membership are documented; sampled human and privileged accounts are included and exception identities are classified correctly.
- [ ] Emergency group membership and changes are restricted and monitored.

---

# Section 4 - Break Glass Accounts

## Task 4.1 Create Emergency Access Accounts

### Accounts

```text
ga-breakglass-01
ga-breakglass-02
```

### Procedure

1. Create two cloud-only users using the tenant's `onmicrosoft.com` domain. Do not federate or synchronize them.
2. Assign each account the Global Administrator role as a permanent, active assignment for emergency use.
3. Register a phishing-resistant authentication method that is independent of normal administrator authentication, such as a FIDO2 security key. Verify it satisfies Microsoft's mandatory MFA requirements for administrative portals; a password alone is not sufficient.
4. If passwords are retained, generate a unique random password of at least 20 characters for each account. Secure credentials separately, restrict access to authorized responders, and document the recovery procedure outside the tenant.
5. Exclude both accounts from Conditional Access policies that could block or restrict emergency sign-in. Monitor sign-in and audit activity and alert on every use.
6. Test sign-in and an administrative task from an approved secure workstation at least every 90 days and after relevant policy changes. Review and document each use.

See [Microsoft's emergency access guidance](https://learn.microsoft.com/en-us/entra/identity/role-based-access-control/security-emergency-access).

The standard lists emergency accounts as excluded from MFA. Treat that as an exclusion from routine Conditional Access MFA policies, not as permission to use password-only administrative access: Microsoft requires MFA for administrative portals. Review this discrepancy with the standard owner.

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

1. Enable **Microsoft Authenticator**, **Temporary Access Pass (TAP)**, and **Passkey (FIDO2)** for their approved user groups. Use Authenticator as the primary method; recommend FIDO2 security keys for administrators and higher-risk users, including the independent emergency methods in Section 4.
2. Configure TAP lifetime, use limits, issuance permissions, and identity verification for onboarding, passwordless registration, and recovery. Deliver passes securely and monitor issuance.
3. Plan Windows Hello for Business for managed corporate Windows devices; configure and validate provisioning as part of the Volume 2 device deployment.
4. Allow SMS only as an approved transitional method where supported, with a retirement plan; disable voice calls when practical after checking existing users and recovery paths. Review Microsoft's [SMS and voice retirement guidance](https://learn.microsoft.com/en-us/entra/identity/authentication/concept-sms-voice-retirement) before relying on either method.
5. Test registration, sign-in, and recovery with a pilot before expanding method scope. Enabling a method does not register it for users or guarantee phishing-resistant MFA.

### Validation

- [ ] Authenticator enabled
- [ ] TAP enabled
- [ ] FIDO2 and recovery tested; Windows Hello for Business handed off to device deployment

---

# Section 7 - Self-Service Password Reset

## Task 7.1 Enable SSPR

### Procedure

Navigate:

```text
Entra Admin Center
> Password Reset
```

1. Set **Self service password reset enabled** to **Selected** and select `SG-Human-Users`. Include both standard and separate administrator accounts in that group; keep emergency, Teams Rooms, HVE, and service accounts out of it.
2. Require **2** authentication methods and enable enough approved SSPR methods for users to register two distinct usable methods. Use combined security information registration for MFA and SSPR; FIDO2 is not a traditional SSPR reset method. Authenticator and OATH tokens count as one method for SSPR, so provide another supported option. See [SSPR authentication methods](https://learn.microsoft.com/en-us/entra/identity/authentication/concept-sspr-howitworks#authentication-methods).
3. Pilot with a non-administrator, then expand group membership to all human users. Test registration and password reset, including the helpdesk recovery path. Review registration reports and remediate users without the required methods.

**Administrator limitation:** Excluding emergency Global Administrators from `SG-Human-Users` does not by itself exclude them from SSPR. Microsoft enables administrator SSPR separately under a stronger administrator policy, and disabling it applies tenant-wide to administrators, conflicting with the standard's SSPR requirement for routine administrators. Review emergency recovery methods and this discrepancy with the security owner; do not assume group omission disables administrator SSPR. See [administrator reset policy differences](https://learn.microsoft.com/en-us/entra/identity/authentication/concept-sspr-policy#administrator-reset-policy-differences).

### Validation

- [ ] Human users can register two supported methods and a non-administrator can reset a password
- [ ] Administrator SSPR and emergency recovery behavior reviewed and documented

---

# Section 8 - MFA Deployment

## Task 8.1 Configure Registration Campaign

### Procedure

Navigate:

```text
Authentication Methods
> Registration Campaign
```

Set the campaign to **Enabled**, target **Microsoft Authenticator**, and include `SG-Human-Users`. Exclude `SG-BreakGlass-Accounts`, `SG-TeamsRooms-Accounts`, `SG-HVE-Accounts`, and `SG-Service-Accounts`; check group membership before enabling. Configure an approved snooze period and limit. Ensure included users are enabled for Authenticator push notifications.

The campaign nudges eligible users after MFA; it is not an initial MFA enrollment mechanism and does not guarantee every user sees a prompt. Provide a verified onboarding and recovery path, including TAP where appropriate. Track the standard's target of 100% human MFA registration using the authentication methods registration report, separately verify SSPR readiness, and investigate exceptions. Do not interpret campaign scope as proof of registration.

### Validation

- [ ] Eligible pilot users receive the expected prompt
- [ ] Human MFA and SSPR registration coverage reviewed; nonhuman accounts and emergency accounts excluded from the campaign

---

# Section 9 - Conditional Access

These policies are a proposed Business Premium baseline, not evidence that a tenant is protected. A Conditional Access Administrator should review and approve the scopes, exclusions, dependencies, and rollback plan before deployment. Portal labels can change.

## Preparation and deployment sequence

1. Verify licensing for every in-scope user: Conditional Access requires Microsoft Entra ID P1 or higher; Business Premium includes P1. Sign-in/user risk conditions require P2 and are not part of this baseline. Check guest licensing and any additional product requirements separately.
2. Inventory existing policies, including Microsoft-managed policies, Security Defaults, per-user MFA, service accounts, guests, shared devices, Teams Rooms, applications, and legacy clients. Identify overlapping controls before adding policies. User-scoped policies do not cover service-principal or managed-identity sign-ins; assess workload identities separately.
3. Verify both emergency accounts and alerting using Section 4. Record the exact emergency accounts or a tightly managed emergency-access security group and exclude them from each restrictive policy below. Protect and audit group membership.
4. Create an assigned security group for a representative pilot, including a non-admin test user. Prepare separate test accounts and registered authentication methods for administrators and guests. Communicate expected prompts and support contacts.
5. The standard's target is **Security Defaults disabled** with Conditional Access in its place. Confirm the transition in an approved change window: the two are not intended to be used together. Keep existing protection until replacement controls are ready; document and approve any coverage gap during the transition. Do not assume report-only or a pilot-only policy protects the rest of the tenant.
6. Create policies in **Report-only**, review actual sign-in results, and resolve impact before enforcement. Enable a tested pilot first, then expand in approved waves to the intended production scope. When changing a policy from **All users** to a pilot group, restore **All users** only after pilot approval. Keep other established protections active.
7. Enforce the all-user MFA and legacy-authentication policies after their pilots pass. Keep both device-compliance policies in report-only until Volume 2 has deployed and verified compliance policies and the required devices. Finish their pilots and enforcement after the Volume 2 handoff; report-only is not enforcement. Plan the mobile app protection and unmanaged-browser paths in Tasks 9.5 and 9.6 before enforcing a broad compliant-device requirement.

For each policy, use **Microsoft Entra admin center > Entra ID > Conditional Access > Policies > New policy**, enter the settings below, and select **Create**. Unless specified, leave conditions unconfigured and session controls at their defaults; do not add a location or platform exclusion without approval. Include the emergency exclusion even while testing so the proposed configuration matches the intended enforced policy.

Policies combine: every applicable enforced policy must be satisfied, and any applicable block wins. The controls selected inside Task 9.4 use **Require all the selected controls**, not **Require one**. Excluding an account from one policy does not exclude it from another.

**Special identities:** All users includes guests and user-based resource or service accounts. Inventory them before enforcement. Teams Rooms resource accounts cannot complete interactive MFA; exclude only the identified room accounts where required, and implement and test the separate supported controls in [Teams Rooms Conditional Access guidance](https://learn.microsoft.com/en-us/microsoftteams/rooms/conditional-access-and-compliance-for-devices). That guidance requires Teams Rooms Pro for the feature; the architecture's Teams Rooms Basic baseline must be reviewed for licensing and supported alternative controls before deployment. Document an owner, compensating controls, expiry, and review date for every non-emergency exception; never use a blanket exclusion for all guests or service accounts. Test guest MFA and device trust with the partner before rollout.

## Task 9.1 Require MFA Policy

| Setting | Configuration |
|---|---|
| Name | `CA-Require-MFA-AllUsers` |
| Users | Include **All users**, including guests; exclude the emergency accounts and individually approved exceptions. For initial enforcement, temporarily replace All users with the pilot group. |
| Target resources | **All resources**; no resource exclusions in the baseline. |
| Conditions | Leave unconfigured; applies to all client app types. |
| Grant | **Grant access > Require multifactor authentication**. |
| State | **Report-only**, then **On** for the approved pilot and production scope. |

Confirm users can register and use their approved methods before enforcement. MFA may be satisfied by an existing authentication claim; a prompt is not expected on every access. Evaluate cross-tenant MFA trust and authentication methods for guests. This general MFA control is not necessarily phishing-resistant; assess stronger methods for administrators separately.

The standard maps this policy to `SG-Human-Users`; this guide deliberately retains **All users** to avoid a protection gap for guests and users omitted from the group. Do not automatically exclude all service, HVE, or room accounts: review each account and document approved exceptions and compensating controls.

### Validation

- [ ] Pilot member sign-ins to a protected application satisfy MFA and the sign-in log shows the policy applied.
- [ ] A guest can complete the intended MFA flow; emergency account is excluded.
- [ ] Production scope is restored to All users when approved, and any exceptions are recorded.

---

## Task 9.2 Block Legacy Authentication

| Setting | Configuration |
|---|---|
| Name | `CA-Block-Legacy-Authentication` |
| Users | Include **All users**; exclude emergency accounts and individually approved, time-limited exceptions. Temporarily use the pilot group for initial enforcement. |
| Target resources | **All resources**. |
| Conditions > Client apps | Set **Configure** to **Yes**; select **Exchange ActiveSync clients** and **Other clients** only. |
| Grant | **Block access**. |
| State | **Report-only**, then **On** for the approved pilot and production scope. |

Review interactive and non-interactive sign-in logs filtered by legacy client app before enforcement. Identify scanners, applications, and user accounts using affected protocols; migrate them to supported modern authentication or document a narrowly scoped exception with a retirement date. The legacy client categories do not mean blocking all modern Exchange ActiveSync traffic. Conditional Access evaluates after first-factor authentication and is not a substitute for disabling unsupported legacy protocols at the service where possible.

### Validation

- [ ] An authorized legacy test sign-in is blocked for an in-scope pilot account, and a modern client still works subject to other policies.
- [ ] Sign-in logs show the expected policy and client type; production scope and remaining exceptions are reviewed.

---

## Task 9.3 Require Compliant Device

| Setting | Configuration |
|---|---|
| Name | `CA-Require-Compliant-Device` |
| Users | Start with the device pilot group; after validation include the approved user population, including guests where compatible. Exclude emergency accounts and documented exceptions. |
| Target resources | Select **Office 365**, Microsoft's Microsoft 365 suite resource, to cover the collaboration services together. Check its current service membership and dependencies before rollout. |
| Conditions | Leave unconfigured for the baseline; test each platform and client type in scope. |
| Grant | **Grant access > Require device to be marked as compliant**. |
| State | **Report-only** until Volume 2 compliance and enrollment prerequisites are met; then **On** for the pilot and approved waves. |

Before enforcement, enroll representative devices, assign platform-specific Intune compliance policies, and confirm their compliance status in Intune and Entra. Include warehouse shared PCs, mobile devices, and any supported room devices in the impact assessment. Unmanaged or noncompliant devices cannot satisfy this policy; plan an approved alternative for BYOD and guests before including them. Microsoft documents that the compliant-device grant itself does not block Intune enrollment, but test the complete enrollment and application flow against all other enforced policies.

Teams, Exchange, and SharePoint have service dependencies; selecting individual services or testing only a Teams sign-in can miss their combined impact. On macOS, iOS, and Android, even report-only compliant-device policies can prompt for device certificate selection. Pilot and communicate these effects.

This existing policy is the guide's managed-device implementation of the standard's `CA-Managed-Windows-Devices` intent; it is broader than Windows. Do not add a duplicate Windows policy without reviewing overlapping scopes. Before enabling it, reconcile its scope with the approved mobile BYOD and unmanaged-browser paths below: an app protection or browser policy cannot override a compliant-device requirement. Document and test narrowly scoped exclusions or a revised policy design for those paths without weakening corporate-device coverage.

### Validation

- [ ] A compliant, supported device can access the targeted services after satisfying all other policies.
- [ ] A noncompliant or unmanaged device cannot access them when the policy is enforced.
- [ ] Shared-device, guest, enrollment, and Teams/Exchange/SharePoint workflows have been tested or have approved exceptions.

---

## Task 9.4 Administrative Access Protection

| Setting | Configuration |
|---|---|
| Name | `CA-Admin-Protection` |
| Users | Pilot with a dedicated group of test administrator accounts. For production, select the built-in directory roles used by administrators and include a separately maintained group for administrators not covered by role targeting. Exclude emergency accounts. |
| Target resources | **All resources**. |
| Conditions | Leave unconfigured. |
| Grant | **Grant access > Require multifactor authentication** and **Require device to be marked as compliant**; select **Require all the selected controls**. |
| State | **Report-only** until administrator devices are compliant and tested in Volume 2; then **On** for the pilot and approved production scope. |

Select at least the roles in [Microsoft's administrator MFA baseline](https://learn.microsoft.com/en-us/entra/identity/conditional-access/policy-old-require-mfa-admin), plus other built-in roles in use, including Intune Administrator and Teams Administrator when assigned. Record the exact selected roles and review new assignments. Conditional Access directory-role targeting does not cover custom roles or administrative-unit-scoped role assignments; include those administrators through a governed group and review membership, including eligible administrators where applicable. Users and roles included in the same policy are a union, not an intersection.

The all-user MFA policy protects in-scope administrators while this combined policy remains report-only, but does not enforce administrator device compliance. Consider a separate, tested phishing-resistant authentication strength for administrators when methods and recovery are ready; the baseline MFA grant alone does not guarantee phishing resistance.

### Validation

- [ ] A pilot administrator using a compliant device can sign in after satisfying MFA.
- [ ] The same administrator cannot access a protected resource from a noncompliant device when the policy is enforced.
- [ ] Built-in, custom-role, and administrative-unit-scoped administrators are accounted for; emergency accounts remain usable.

---

## Task 9.5 Plan mobile BYOD app protection

The standard calls for `CA-Mobile-BYOD` and Intune app protection for personal iOS and Android devices. Complete and test the Intune prerequisites before enforcing this policy; this is a Volume 2 handoff, not a Volume 1 exit condition.

1. In Intune, create and assign iOS/iPadOS and Android app protection policies to the approved human-user pilot, including supported Outlook, Teams, OneDrive, Word, Excel, PowerPoint, and Edge apps as required. Configure an app PIN and biometric access per the supported platform settings, corporate-data encryption, restrictions on saving to personal storage and copying to unmanaged apps, and a selective-wipe process. Test policy application and selective wipe without removing personal data.
2. Verify licensing, supported app versions and broker prerequisites. App-based Conditional Access requires Entra device registration and a broker: Microsoft Authenticator on iOS/iPadOS or Company Portal on Android. Unsupported apps cannot satisfy the app protection grant.
3. Create `CA-Mobile-BYOD` in **Report-only** for an approved human-user pilot, excluding emergency accounts and documented exceptions. Target the approved Microsoft 365 resources; select **iOS** and **Android** and **Mobile apps and desktop clients**. Require **app protection policy**. The separately enforced Task 9.1 policy supplies MFA; if MFA is also selected in this policy, require **all** selected controls. Do not use the retired **Require approved client app** grant for a new policy.
4. Review the overlap with Task 9.3 and administrator policy 9.4 before testing: a personal device without compliance cannot pass either applicable compliant-device policy merely by meeting app protection. Scope an approved alternative explicitly, including browser and unknown-platform handling. Do not exclude administrators from their compliant-device control to enable BYOD without security approval.
5. Review report-only results, then enforce for the pilot and approved waves. Test a protected app, an unsupported or unprotected app, MFA, and recovery. App-protection report-only failures do not necessarily predict the outcome after the grant is enforced; verify with real pilot sign-ins.

### Validation

- [ ] Supported mobile apps receive the intended protection and can access resources after MFA.
- [ ] Unprotected or unsupported app access is blocked for the policy scope; personal-device exceptions and remaining access paths are reviewed.

See [Microsoft's app protection Conditional Access guidance](https://learn.microsoft.com/en-us/entra/identity/conditional-access/policy-all-users-approved-app-or-app-protection) and [grant control requirements](https://learn.microsoft.com/en-us/entra/identity/conditional-access/concept-conditional-access-grant#require-app-protection-policy).

---

## Task 9.6 Plan unmanaged browser access

The standard permits MFA-protected browser access from personal computers, with optional download restrictions. Decide whether this access is approved; if not, retain the compliant-device block. If approved, document the affected users, resources, data risks, and the changes to Task 9.3 needed to permit it. The administrator policy in Task 9.4 still requires a compliant device.

For a restricted pilot, create `CA-Unmanaged-Browser-Access` in **Report-only** with the approved user scope, emergency exclusion, **Office 365** target, and **Browser** client condition. Task 9.1 provides MFA. If restricting downloads, select **Use app enforced restrictions** under **Session** and separately configure the supported SharePoint/OneDrive and Exchange restrictions; the session control alone does not configure them. Test supported browsers, managed and unmanaged devices, downloads, print, and mobile or desktop app access. Do not assume these restrictions cover every service or prevent screenshots.

Review overlapping policies and enforce only after the alternative scope and service settings are approved. Unmanaged browser access is not available while an applicable policy still requires a compliant device. See [application-enforced restrictions](https://learn.microsoft.com/en-us/entra/identity/conditional-access/policy-all-users-app-enforced-restrictions) and [SharePoint unmanaged-device access](https://learn.microsoft.com/en-us/sharepoint/control-access-from-unmanaged-devices).

### Validation

- [ ] The chosen allow or block behavior and supported download restrictions are verified for the pilot.
- [ ] Managed devices and administrator access retain their intended controls.

---

## Task 9.7 Plan Teams Rooms and HVE identity controls

- **Teams Rooms:** Keep dedicated resource accounts in `SG-TeamsRooms-Accounts`, outside human registration and SSPR scopes. Where interactive MFA must be excepted, implement and test the supported dedicated Teams Rooms controls described under **Special identities** above; confirm Teams Rooms licensing first. Do not claim `CA-TeamsRooms` is operational until the actual room sign-in and meeting workflows pass.
- **HVE:** If used, keep dedicated HVE identities in `SG-HVE-Accounts` and out of human registration and SSPR scopes. Assign an owner and purpose per account, prohibit routine human use, protect credentials, and prefer OAuth where supported. Review [HVE requirements and limits](https://learn.microsoft.com/en-us/exchange/mail-flow-best-practices/high-volume-mails-m365), including internal-recipient scope, the dedicated endpoint, and billing requirements. Test a real submission and monitor usage.
- The standard names `CA-HVE-ServiceAccounts`, but does not specify supported settings. Do not assume a user-scoped Conditional Access policy can protect every SMTP or application-only HVE flow. Verify current Microsoft support and licensing for the actual authentication flow, design and test applicable controls, and record any residual risk. If basic SMTP requires an exception to the legacy-authentication block, approve it per account with compensating controls and an expiry; prefer migration to OAuth.
- For other service identities, prefer managed identities or service principals where supported; inventory permissions, credential ownership, rotation, and monitoring. User-scoped Conditional Access does not cover service-principal sign-ins.

### Validation

- [ ] Applicable room and HVE workflows and exception controls tested, or dependencies and risks documented.
- [ ] Service identities have owners, purpose, credential controls, and a review schedule.

## Validation, monitoring, and rollback

1. Use **Conditional Access > Policies > What If** for each pilot identity, resource, client, and device scenario, including an emergency account. What If does not evaluate service dependencies and does not replace real sign-ins.
2. Review individual **Entra ID > Monitoring & health > Sign-in logs** entries and their **Conditional Access** and **Report-only** tabs. A report-only **User action required** result is not a confirmed pass; report-only does not actually challenge the user. Investigate failures and unexpected **Not applied** results.
3. Perform controlled real sign-ins for a normal user, administrator, guest, shared-device user, and approved exception as applicable. Test compliant and noncompliant devices, a modern client, and an authorized legacy test. Check Teams, Exchange, and SharePoint workflows and record timestamps, policy results, and support tickets without storing credentials or tokens.
4. During each enforcement wave monitor sign-in failures, emergency-account activity, and support reports. Record the policy owner, approved scope, exclusions, policy state, change ticket, and review date.
5. If access is disrupted, use an unaffected authorized administrator or the tested emergency account to set the affected policy to **Report-only** or **Off**, or restore its previously approved scope. Review all other applicable policies; disabling one may not remove another block. Record the change, notify the owner, investigate sign-in logs, and re-pilot before re-enforcement.

References: [Plan a Conditional Access deployment](https://learn.microsoft.com/en-us/entra/identity/conditional-access/plan-conditional-access), [block legacy authentication](https://learn.microsoft.com/en-us/entra/identity/conditional-access/policy-block-legacy-authentication), [require device compliance](https://learn.microsoft.com/en-us/entra/identity/conditional-access/policy-all-users-device-compliance), [report-only results](https://learn.microsoft.com/en-us/entra/identity/conditional-access/concept-conditional-access-report-only), and [service dependencies](https://learn.microsoft.com/en-us/entra/identity/conditional-access/service-dependencies).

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
- [ ] Human-user registration coverage and exception identities reviewed

## Security

- [ ] MFA and legacy-authentication policies enforced for the approved production scope
- [ ] Device-compliance policies and deferred enforcement recorded for Volume 2
- [ ] BYOD, unmanaged-browser, Teams Rooms, and HVE paths approved and tested or handed off with dependencies and risks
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
- [ ] Conditional Access MFA and legacy-authentication rollout complete; device-compliance handoff documented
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