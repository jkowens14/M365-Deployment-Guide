import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "apply_discovery_review", ROOT / "scripts" / "apply_discovery_review.py"
)
APPLY = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(APPLY)


class ApplyDiscoveryReviewTests(unittest.TestCase):
    def test_requires_explicit_apply_and_preserves_surrounding_assessment(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            project = Path(temp_dir)
            template = project / "Brownfield" / "Current-State-vs-Target-State.md"
            target = (
                project
                / "Brownfield"
                / "Tenants"
                / "example.com"
                / "Assessments"
                / "Current-State-vs-Target-State.md"
            )
            template.parent.mkdir(parents=True)
            target.parent.mkdir(parents=True)
            original = (
                "# Assessment\n\nManual executive summary.\n\n"
                "<!-- DISCOVERY-REVIEW:START -->\n"
                "_Discovery evidence review has not been applied._\n"
                "<!-- DISCOVERY-REVIEW:END -->\n\n"
                "## Gap Matrix\n\nManual gap ratings remain unchanged.\n"
            )
            template.write_text(original, encoding="utf-8")
            target.write_text(original, encoding="utf-8")
            evidence = project / "Evidence" / "run"
            evidence.mkdir(parents=True)
            review_path = evidence / "assessment-refresh.json"
            review_path.write_text(
                json.dumps(
                    {
                        "SchemaVersion": 1,
                        "TenantId": "f64de3fb-c851-4759-9e6f-63c997dd26f7",
                        "TenantKey": "example.com",
                        "CollectedAtUtc": "2026-12-15T12:00:00Z",
                        "Observations": [
                            {
                                "Area": "Identity",
                                "ObservedValue": {"Users": 5, "Label": "A|B"},
                                "Status": "Available",
                                "Evidence": "user-summary.csv",
                            }
                        ],
                        "PotentialGapsToValidate": [],
                        "DataLimitations": [],
                    }
                ),
                encoding="utf-8",
            )
            previous_backup = evidence / "backups" / "Current-State-vs-Target-State.md"
            previous_backup.parent.mkdir()
            previous_backup.write_text("Earlier template backup", encoding="utf-8")

            self.assertIsNone(APPLY.apply_review(review_path, project, False))
            self.assertEqual(target.read_text(encoding="utf-8"), original)

            backup = APPLY.apply_review(review_path, project, True)
            updated = target.read_text(encoding="utf-8")
            self.assertEqual(backup.read_text(encoding="utf-8"), original)
            self.assertEqual(previous_backup.read_text(encoding="utf-8"), "Earlier template backup")
            self.assertIn("Manual executive summary.", updated)
            self.assertIn("Manual gap ratings remain unchanged.", updated)
            self.assertIn(r"A\|B", updated)
            self.assertEqual(updated.count("DISCOVERY-REVIEW:START"), 1)

    def test_creates_tenant_assessment_from_template_when_missing(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            project = Path(temp_dir)
            template = project / "Brownfield" / "Current-State-vs-Target-State.md"
            template.parent.mkdir(parents=True)
            template.write_text(
                "# Template\n\n<!-- DISCOVERY-REVIEW:START -->\n"
                "Placeholder\n<!-- DISCOVERY-REVIEW:END -->\n",
                encoding="utf-8",
            )
            evidence = (
                project
                / "Brownfield"
                / "Tenants"
                / "example.com"
                / "Discovery"
                / "Evidence"
                / "run"
            )
            evidence.mkdir(parents=True)
            review_path = evidence / "assessment-refresh.json"
            review_path.write_text(
                json.dumps(
                    {
                        "SchemaVersion": 1,
                        "TenantId": "f64de3fb-c851-4759-9e6f-63c997dd26f7",
                        "TenantKey": "example.com",
                        "CollectedAtUtc": "2026-12-15T12:00:00Z",
                        "Observations": [],
                        "PotentialGapsToValidate": [],
                        "DataLimitations": [],
                    }
                ),
                encoding="utf-8",
            )

            backup = APPLY.apply_review(review_path, project, True)
            target = (
                project
                / "Brownfield"
                / "Tenants"
                / "example.com"
                / "Assessments"
                / "Current-State-vs-Target-State.md"
            )
            self.assertTrue(target.is_file())
            self.assertEqual(backup.read_text(encoding="utf-8"), template.read_text(encoding="utf-8"))
            self.assertIn("### Discovery Evidence Review", target.read_text(encoding="utf-8"))

    def test_existing_unmarked_tenant_assessment_keeps_manual_current_state(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            project = Path(temp_dir)
            template = project / "Brownfield" / "Current-State-vs-Target-State.md"
            template.parent.mkdir(parents=True)
            template.write_text(
                "# Template\n\n## Current State\n\nTemplate summary.\n",
                encoding="utf-8",
            )
            target = (
                project
                / "Brownfield"
                / "Tenants"
                / "example.com"
                / "Assessments"
                / "Current-State-vs-Target-State.md"
            )
            target.parent.mkdir(parents=True)
            target.write_text(
                "# Tenant Assessment\n\n## Current State\n\n"
                "Assessor notes: verified the emergency accounts.\n",
                encoding="utf-8",
            )
            evidence = project / "Evidence" / "run"
            evidence.mkdir(parents=True)
            review_path = evidence / "assessment-refresh.json"
            review_path.write_text(
                json.dumps(
                    {
                        "SchemaVersion": 1,
                        "TenantId": "f64de3fb-c851-4759-9e6f-63c997dd26f7",
                        "TenantKey": "example.com",
                        "CollectedAtUtc": "2026-12-15T12:00:00Z",
                        "Observations": [],
                        "PotentialGapsToValidate": [],
                        "DataLimitations": [],
                    }
                ),
                encoding="utf-8",
            )

            APPLY.apply_review(review_path, project, True)
            updated = target.read_text(encoding="utf-8")
            self.assertIn("Assessor notes: verified the emergency accounts.", updated)
            self.assertIn("### Discovery Evidence Review", updated)
            self.assertEqual(updated.count("DISCOVERY-REVIEW:START"), 1)


if __name__ == "__main__":
    unittest.main()
