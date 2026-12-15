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
| ID | Stable finding or risk identifier |
| Category and affected scope | Service, population, or asset in scope |
| Finding and evidence | Observed condition, source, confidence, and evidence date |
| Risk statement | Cause, event, and business impact |
| Inherent impact and likelihood | Assessment before considering controls |
| Existing controls | Controls and evidence that affect residual risk |
| Residual impact and likelihood | Assessment after considering existing controls |
| Risk rating | Calculated from impact multiplied by likelihood |
| Suggested remediation priority | Initial P1-P4 scheduling suggestion; document its source |
| Approved remediation priority | Owner-approved P1-P4 urgency, separate from risk rating |
| Owner and treatment | Accountable individual, response, plan, and target date |
| Acceptance decision | Approver, rationale, acceptance date, and next review date |
| Status | Needs Assessment, Open, Treatment Planned, Accepted, Mitigated - Verify, Reopened, Closed, or Not a Risk |

Use [Risk-Register.md](../Risk-Register/Risk-Register.md) to review Maester findings and maintain assessed risks. Use [Risk-Scoring-Model.md](Risk-Scoring-Model.md) for risk rating, [Remediation-Priority-Matrix.md](Remediation-Priority-Matrix.md) for scheduling urgency, and [Remediation-Tracker.md](../Remediation-Roadmap/Remediation-Tracker.md) for delivery tracking. Maester-generated categories cover the four core Microsoft 365 areas; use the dashboard category override for Azure, Licensing, or Operations findings.

## Phase 1 - Discovery

Collect tenant inventory, licensing, identity, devices, security, collaboration, Azure, and service health evidence. Use the documents in [../Discovery](../Discovery/) as the collection checklist. The baseline importer creates tenant-scoped copies under `Brownfield/Tenants/<tenant-key>/Discovery/` and refreshes the automated inventory block on later runs. Review unavailable sources and complete qualitative findings manually; aggregate counts do not prove control effectiveness. Edit the tenant documents in the dashboard's **Discovery assessment** view.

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