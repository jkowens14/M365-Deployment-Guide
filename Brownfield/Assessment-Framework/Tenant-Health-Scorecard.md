# Tenant Health Scorecard

**Tenant:**  
**Assessment date:**  
**Assessor / reviewer:**  

## Scoring rubric

Score each applicable control using evidence:

| Control result | Points |
|---|---:|
| Meets the approved requirement | 2 |
| Partially meets it or has a documented gap | 1 |
| Does not meet it | 0 |

Mark a control **Not assessed** when evidence is unavailable; do not score it as met. Mark a control **Not applicable** only with a reviewer-approved rationale. Exclude approved not-applicable controls from the denominator. Report assessment coverage separately:

`Coverage = assessed in-scope controls / (in-scope controls - approved not-applicable controls) × 100`

For each area, calculate `area score = points earned / (2 × assessed applicable controls) × 100`. An area with no assessed applicable controls has no score. Calculate the overall score as `sum(area weight × area score) / sum(weights for scored areas)`. The weights below total 100; if a whole area is approved not applicable, renormalize using only the weights for scored areas. Show the overall score as **provisional** whenever coverage is below 100%, and list the unassessed controls.

| Area | Weight | Assessed / applicable controls | Area score (0-100) | Weighted contribution |
|---|---:|---:|---:|---:|
| Identity | 20 | | | |
| Conditional Access | 20 | | | |
| Device Management | 20 | | | |
| Defender | 15 | | | |
| Exchange | 10 | | | |
| Teams | 5 | | | |
| SharePoint | 5 | | | |
| Operations | 5 | | | |
| **Total** | **100** | | **Coverage: ___%** | **Overall: ___%** |

Record evidence and the control-level result in the assessment workpapers. Do not calculate a score by counting checked boxes.

---

## Total Score

| Result | Rating |
|---:|---|
| 90-100 | Excellent |
| 80-89 | Good |
| 70-79 | Fair |
| 60-69 | Poor |
| <60 | Critical |

These bands describe the health score only. Risk ratings and P1-P4 remediation priorities are assigned separately; see [Risk-Scoring-Model.md](Risk-Scoring-Model.md) and [Remediation-Priority-Matrix.md](Remediation-Priority-Matrix.md).