# Risk Register

Use the [risk-scoring model](../Assessment-Framework/Risk-Scoring-Model.md) for impact, likelihood, and ratings. Keep owner-approved remediation urgency separate using the [remediation priority matrix](../Assessment-Framework/Remediation-Priority-Matrix.md). Link treatment work to the [remediation tracker](../Remediation-Roadmap/Remediation-Tracker.md).

## What belongs in the register

Maester failures and investigation results are **findings for review**, not confirmed business risks. Review whether the control applies, verify the evidence, and write a cause-event-impact statement before promoting a finding into the assessed risk register. Findings that do not represent a risk must have a decision note. If several findings describe the same underlying exposure, create or select one assessed risk and use **Consolidate under assessed risk ID** on the duplicate findings so the relationship remains traceable. Manually identified risks can be added from the local dashboard.

Use a statement in this form: **Because [cause or condition], [event] may occur, resulting in [business, security, privacy, compliance, or operational impact].**

## Scoring

Risk score = impact value × likelihood value.

| Value | Impact | Likelihood |
|---:|---|---|
| 1 | Low | Rare |
| 2 | Medium | Possible |
| 3 | High | Likely |
| 4 | Critical | Almost Certain |

| Score | Rating |
|---:|---|
| 1-3 | Low |
| 4-7 | Moderate |
| 8-11 | High |
| 12-16 | Critical |

Record inherent impact and likelihood before considering existing controls. Record residual impact and likelihood after considering controls. Scores and ratings are calculated from those selections. Document the evidence and assumptions behind both assessments; do not score an unknown value as zero.

Maester severity may seed a **suggested** P1-P4 priority. The risk owner must set **Approved Priority** separately. P1-P4 is scheduling urgency, not a risk rating.

## Risk lifecycle

| Status | Meaning |
|---|---|
| Needs Assessment | Finding or manually entered item awaiting risk review |
| Open | Assessed risk requiring a decision or treatment |
| Treatment Planned | Owner, response, approved priority, plan, and target date recorded |
| Accepted | Authorized acceptance with approver, rationale, acceptance date, and review date |
| Mitigated - Verify | Treatment is reported complete; residual assessment and evidence need review |
| Reopened | A previously mitigated or closed risk has returned |
| Closed | Closure evidence has been recorded and reviewed |
| Not a Risk | Reviewed finding dismissed with a decision note |

A passing Maester result is evidence for review; it does not automatically close a risk. Reassess accepted risks by their review date. Keep the finding, evidence, owner, and linked remediation traceable when updating a decision.

## Editing

Use `python3 scripts/remediation-dashboard.py --tenant-key <primary-domain>` and select **Risk register**. Changes are saved to the selected tenant's risk register and are preserved by subsequent Maester imports.
