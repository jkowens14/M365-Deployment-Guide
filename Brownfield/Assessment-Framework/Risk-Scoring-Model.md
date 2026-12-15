# Risk Scoring Model

Risk = Impact × Likelihood

## Impact

| Value | Description |
|---------|---------|
| 1 | Low |
| 2 | Medium |
| 3 | High |
| 4 | Critical |

## Likelihood

| Value | Description |
|---------|---------|
| 1 | Rare |
| 2 | Possible |
| 3 | Likely |
| 4 | Almost Certain |

## Risk rating

| Score | Risk rating |
|----------|----------|
| 12-16 | Critical |
| 8-11 | High |
| 4-7 | Moderate |
| 1-3 | Low |

This rating describes assessed risk from impact and likelihood. It is not a remediation priority and does not assign a P1-P4 value.

Assess likelihood against the time horizon documented in the assessment scope. Apply the same horizon consistently and record the evidence and assumptions behind the rating. The qualitative labels are not exact probability ranges unless the organization has adopted and documented those ranges.

Consider confidentiality, integrity, availability, privacy, compliance, financial, and operational consequences when rating impact. Use the organization's approved impact definitions where available; record material tenant-specific assumptions rather than treating the labels as universal thresholds.

Use these qualitative descriptions as calibration prompts, not substitutes for the organization's approved rubric:

| Level | Impact guidance | Likelihood guidance |
|---|---|---|
| Low / Rare | Limited, localized effect with routine recovery | Requires unusual conditions; no supporting indicators are known |
| Medium / Possible | Noticeable but contained effect or recoverable service disruption | A credible path exists, but important conditions are uncertain |
| High / Likely | Significant service, data, compliance, or operational effect | Enabling conditions are present or similar events have occurred |
| Critical / Almost Certain | Severe, broad, or prolonged organizational impact | The event is expected or has recurring direct indicators |

## Required decision fields

| Field | Guidance |
|---|---|
| Inherent score | Score before compensating controls |
| Residual score | Score after compensating controls |
| Evidence | Data supporting impact and likelihood |
| Compensating control | Existing control that reduces or detects the risk |
| Owner | Individual accountable for remediation or acceptance |
| Review date | Date by which status and residual risk must be reassessed |

Set remediation urgency separately using [Remediation-Priority-Matrix.md](Remediation-Priority-Matrix.md). Maester severity or risk rating may inform that decision, but neither automatically determines the owner-approved remediation priority. The risk register calculates inherent and residual scores from the selected impact and likelihood values; incomplete assessments remain unrated rather than being treated as zero.