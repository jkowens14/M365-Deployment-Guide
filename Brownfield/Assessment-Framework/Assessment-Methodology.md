# Assessment Methodology

## Purpose

This methodology produces evidence-based findings for an existing Microsoft 365 tenant. Assessments should distinguish between verified configuration, inferred configuration, and items that could not be validated.

## Required inputs

- Tenant ID and primary domain
- Organization and contact information
- Assessment owner and reviewer
- Assessment date and source-system validation date
- License entitlements and product availability
- Scope, exclusions, and data-retention requirements
- Required read or delegated permissions

Do not collect passwords or authentication secrets. Store exported evidence according to the organization's privacy and retention policy.

## Finding record

Every finding should include:

| Field | Requirement |
|---|---|
| ID | Stable identifier, such as `ID-001` |
| Category | Identity, endpoint, security, collaboration, Azure, licensing, or operations |
| Title | Short description of the gap |
| Evidence | Screenshot, export, policy ID, query, or control reference |
| Confidence | Confirmed, likely, or unable to validate |
| Current state | Observed configuration |
| Target state | Required baseline or approved exception |
| Impact | Confidentiality, integrity, availability, compliance, or operational effect |
| Likelihood | Rare, possible, likely, or almost certain |
| Score | Impact multiplied by likelihood |
| Priority | P1, P2, P3, or P4 |
| Owner | Accountable individual or team |
| Remediation | Action, prerequisites, and validation method |
| Target date | Agreed implementation deadline |
| Status | Open, in progress, accepted, mitigated, or closed |

Use [Risk-Scoring-Model.md](Risk-Scoring-Model.md) for scoring and [Remediation-Tracker.md](../Remediation-Roadmap/Remediation-Tracker.md) for delivery tracking.

## Phase 1 - Discovery

Collect tenant inventory, licensing, identity, devices, security, collaboration, Azure, and service health evidence. Use the documents in [../Discovery](../Discovery/) as the collection checklist.

---

## Phase 2 - Assessment

Review Entra ID, Intune, Defender, Exchange, Teams, SharePoint, Azure, licensing, and operational controls against the applicable shared standards.

---

## Phase 3 - Gap Analysis

Compare observed state with approved target state. Record verified gaps separately from items that require owner confirmation.

Use [../Current-State-vs-Target-State.md](../Current-State-vs-Target-State.md).

---

## Phase 4 - Risk Analysis

Identify security, operational, availability, privacy, and compliance risks. Validate impact and likelihood with the customer and account for compensating controls.

Use [../Risk-Register/Risk-Register.md](../Risk-Register/Risk-Register.md).

---

## Phase 5 - Remediation Planning

Create prioritized remediation actions with owners, prerequisites, target dates, rollback expectations, and validation steps.

Use [../Remediation-Roadmap/Remediation-Tracker.md](../Remediation-Roadmap/Remediation-Tracker.md).

## Quality review

Before issuing the report:

- A second reviewer has checked evidence references.
- Confidence levels are explicit.
- Priority scoring is consistent.
- Recommendations account for dependencies and user impact.
- Accepted risks identify an approver and review date.
- Reassessment actions and dates are assigned.