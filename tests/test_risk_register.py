import tempfile
import unittest
from pathlib import Path

from risk_register import (
    calculate_risk,
    create_risk_row,
    load_risk_register,
    normalize_risk_row,
    save_risk_register,
    validate_risk_item,
)


class RiskRegisterTests(unittest.TestCase):
    def test_risk_scores_follow_documented_rating_bands(self):
        self.assertEqual(calculate_risk("Low", "Rare"), ("1", "Low"))
        self.assertEqual(calculate_risk("Medium", "Possible"), ("4", "Moderate"))
        self.assertEqual(calculate_risk("High", "Likely"), ("9", "High"))
        self.assertEqual(calculate_risk("Critical", "Almost Certain"), ("16", "Critical"))
        self.assertEqual(calculate_risk("", "Likely"), ("", ""))

    def test_legacy_open_rows_without_assessment_become_review_candidates(self):
        unassessed = normalize_risk_row({
            "Maester Test ID": "MT.0001",
            "Risk Status": "Open",
            "Impact": "To assess",
            "Likelihood": "To assess",
        })
        assessed = normalize_risk_row({
            "Maester Test ID": "MT.0002",
            "Risk Status": "Open",
            "Impact": "High",
            "Likelihood": "Likely",
        })
        self.assertEqual(unassessed["Risk Status"], "Needs Assessment")
        self.assertEqual(assessed["Risk Status"], "Open")

    def test_risk_lifecycle_requires_review_decisions(self):
        item = create_risk_row()
        item.update({
            "Risk Statement": "Because access controls are weak, an attacker may access protected data.",
            "Affected Scope": "Microsoft 365 tenant authentication",
            "Assessment Confidence": "Confirmed",
            "Inherent Impact": "High",
            "Inherent Likelihood": "Likely",
            "Approved Priority": "P1",
            "Owner": "Security",
            "Review Date": "2027-01-01",
            "Evidence": "Service-owner validation.",
            "Evidence Date": "2026-12-14",
        })
        item["Inherent Score"], item["Inherent Rating"] = calculate_risk(
            item["Inherent Impact"],
            item["Inherent Likelihood"],
        )
        item["Risk Status"] = "Open"
        validate_risk_item(item)

        item["Risk Status"] = "Accepted"
        with self.assertRaisesRegex(ValueError, "treatment response"):
            validate_risk_item(item)
        item.update({
            "Treatment Response": "Accept",
            "Accepted By": "Risk owner",
            "Acceptance Date": "2026-12-14",
            "Acceptance Rationale": "Business exception with compensating control.",
            "Review Date": "2027-03-14",
            "Residual Impact": "Medium",
            "Residual Likelihood": "Possible",
        })
        validate_risk_item(item)

    def test_risk_register_persists_candidate_and_assessed_sections(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "Risk-Register.md"
            path.write_text("# Risk Register\n\nGuidance.\n", encoding="utf-8")
            candidate = create_risk_row()
            assessed = create_risk_row()
            assessed.update({
                "Risk Status": "Open",
                "Risk Statement": "A documented business risk.",
            })
            save_risk_register(
                path,
                [candidate, assessed],
                "**Latest source:** [Maester result](../Results/run/report.json)",
            )

            content, _, rows, source = load_risk_register(path)
            self.assertIn("# Findings for Risk Review", content)
            self.assertIn("# Assessed Risks", content)
            self.assertEqual(len(rows), 2)
            self.assertEqual(source, "**Latest source:** [Maester result](../Results/run/report.json)")
            self.assertEqual(
                sum(row["Risk Status"] == "Needs Assessment" for row in rows.values()),
                1,
            )


if __name__ == "__main__":
    unittest.main()
