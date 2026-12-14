# Security Baseline Standard

## Purpose

Define common security-control expectations across Microsoft 365 workloads.

## Identity

- MFA and Conditional Access are required for supported interactive access.
- Legacy authentication is disabled.
- Privileged roles use separate accounts and time-bound elevation.

## Endpoints

- Devices must be enrolled and compliant before accessing sensitive corporate data.
- Enable encryption, endpoint protection, and supported security baselines.
- Monitor Defender alerts, risk, vulnerabilities, and update status.

## Email

- Authenticate sending domains with SPF, DKIM, and DMARC.
- Enable anti-phishing and anti-malware controls with a risk-based rollout.
- Restrict external sender presentation and forwarding according to business need.

## Collaboration

- Enable external sharing only at approved scopes.
- Protect sensitive files with sensitivity labels or information protection controls where licensing permits.
- Review stale Teams, SharePoint, and OneDrive sharing where ownership cannot be established.

## Monitoring

- Define log retention and alert routing before production rollout.
- Alert on privileged-role changes, break-glass use, malware, risky sign-in, mass deletion, and high-impact policy changes.
- Assign incident owners and response procedures.

## Exceptions

Exceptions require a business owner, technical owner, risk assessment, compensating controls, expiration date, and approval for P1 or P2 risk.