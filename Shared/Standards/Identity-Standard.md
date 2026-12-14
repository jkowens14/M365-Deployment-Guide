# Identity Standard

## Purpose

Establish baseline Entra ID identity and account-management controls.

## Account model

- Assign individual accounts to people.
- Separate privileged administration from daily productivity.
- Use dedicated privileged roles with time-bound elevation where supported.
- Do not use shared user accounts.
- Create guest accounts only for a documented business purpose and sponsor.

## Authentication

- Require MFA for all supported interactive users.
- Prefer phishing-resistant authentication for administrators.
- Disable legacy authentication.
- Enable and monitor self-service password reset.
- Protect account recovery with MFA and validation controls.

## Administrative roles

- Use least privilege.
- Prefer Microsoft Entra built-in roles instead of Global Administrator.
- Eliminate standing Global Administrator assignments when privileged identity management is available.
- Review role assignments at least quarterly.

## Lifecycle

- Provision accounts through an approved request or HR system.
- Join users to required groups.
- Revoke active sessions and review owned resources during offboarding.
- Remove licenses and privileged roles after retention requirements are satisfied.
- Reassess inactive and stale guest accounts regularly.

## Monitoring

Alert on break-glass use, risky sign-in, impossible travel, new MFA methods, privilege changes, and repeated authentication failures.