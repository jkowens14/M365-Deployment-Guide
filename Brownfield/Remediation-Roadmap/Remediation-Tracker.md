# Remediation Tracker

Every action should trace to a finding and risk register entry. Preserve identifiers when work is exported to a project or ticketing system.

## Summary

| Priority | Total | Open | In Progress | Validation Pending | Complete |
|----------|----------|----------|----------|----------|----------|
| P1 | | | | | |
| P2 | | | | | |
| P3 | | | | | |
| P4 | | | | | |

In tenant-specific assessment folders, the Maester importer calculates these counts from the active remediation table. The priority is a suggested remediation scheduling urgency, not the risk score. Open includes not-started, in-progress, validation-pending, and reopened work; Complete and legacy Closed statuses count as closed. A validation-pending item remains open until an owner confirms closure.

Maester-managed rows include an automatically suggested Category and its Category Source. The importer assigns Identity, Endpoint Management, Security, or Collaboration when a unique match is found. Ambiguous or unmatched rows use Unassigned / Other. Use the local dashboard to assign Azure, Licensing, Operations, or correct an area; manual category selections are preserved on later imports.

---

# Active Remediation Items

| ID | Finding ID | Risk ID | Priority | Owner | Status | Target Date | Validation evidence |
|----|----|----|----|----|----|----|----|
| REM-001 | | | P1 | | Not Started | | |
| REM-002 | | | P1 | | In Progress | | |
| REM-003 | | | P2 | | Complete | | |

## Implementation record

### REM-001

**Scope:**  
**Prerequisites:**  
**Implementation steps:**  
**Rollback:**  
**Validation:**  
**Evidence:**  
**Business impact:**  
**Approval:**  

---

# Priority Definitions

## P1 - Critical

Immediate security or operational risk.

Examples:

- No MFA
- Legacy Authentication
- Missing Break Glass Accounts

---

## P2 - High

Significant security improvement.

Examples:

- Defender Gaps
- BitLocker Gaps
- Intune Enrollment Gaps

---

## P3 - Medium

Governance and operational improvements.

Examples:

- Teams Governance
- SharePoint Governance

---

## P4 - Low

Optimization opportunities.

Examples:

- License Optimization
- Naming Standard Cleanup