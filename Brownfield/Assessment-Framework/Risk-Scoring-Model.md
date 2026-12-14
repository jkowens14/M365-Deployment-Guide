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

## Priority

| Score | Priority |
|----------|----------|
| 12-16 | P1 |
| 8-11 | P2 |
| 4-7 | P3 |
| 1-3 | P4 |

## Required decision fields

| Field | Guidance |
|---|---|
| Inherent score | Score before compensating controls |
| Residual score | Score after compensating controls |
| Evidence | Data supporting impact and likelihood |
| Compensating control | Existing control that reduces or detects the risk |
| Owner | Individual accountable for remediation or acceptance |
| Review date | Date by which status and residual risk must be reassessed |

P1 risks require immediate executive or security attention. P2 risks require a time-bound remediation plan. P3 risks should be scheduled through normal governance. P4 risks are optimization opportunities and should not displace P1 or P2 work.