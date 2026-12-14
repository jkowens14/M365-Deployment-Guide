# Conditional Access Standard

## Purpose

Define baseline Conditional Access policy design for Microsoft Entra ID.

## Baseline requirements

- Require strong MFA for privileged roles.
- Require MFA for interactive cloud application access unless an approved exception exists.
- Block legacy authentication.
- Apply risk-based controls for high-risk sign-ins.
- Require compliant or approved managed devices for sensitive resources.
- Exclude emergency access accounts only from the minimum policies required for recovery.
- Test report-only policy impact before enforcement.

## Emergency access

- Maintain at least two dedicated break-glass accounts.
- Use strong, separately stored credentials and phishing-resistant authentication where available.
- Monitor and alert on break-glass use.
- Test emergency access at least annually.
- Review emergency access exclusions when policies change.

## Validation

- Confirm policy state and assignment scope.
- Use What If for representative users and device states.
- Verify report-only impact before enabling.
- Test a pilot workstation and a representative unmanaged device.
- Verify emergency access independently.

## Exceptions

Every exception must record an owner, scope, start and end dates, compensating control, and review date.