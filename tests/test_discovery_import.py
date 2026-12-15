import json
import csv
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class DiscoveryImportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        scripts = self.root / "scripts"
        scripts.mkdir()
        for name in (
            "apply_discovery_review.py",
            "discovery-to-markdown.py",
            "discovery_assessment.py",
            "discovery_reports.py",
        ):
            shutil.copy(ROOT / "scripts" / name, scripts / name)
        shutil.copytree(
            ROOT / "Brownfield" / "Discovery",
            self.root / "Brownfield" / "Discovery",
        )
        shutil.copy(
            ROOT / "Brownfield" / "Current-State-vs-Target-State.md",
            self.root / "Brownfield" / "Current-State-vs-Target-State.md",
        )
        self.evidence = self.root / "evidence" / "run-1"
        self.evidence.mkdir(parents=True)

    def tearDown(self):
        self.temp.cleanup()

    def write_snapshot(self, run_name="run-1", **overrides):
        evidence = self.root / "evidence" / run_name
        evidence.mkdir(parents=True, exist_ok=True)
        snapshot = {
            "SchemaVersion": 1,
            "TenantId": "11111111-1111-4111-8111-111111111111",
            "GeneratedAtUtc": "2026-12-15T12:00:00Z",
            "Discovery": {
                "SchemaVersion": 1,
                "TenantId": "11111111-1111-4111-8111-111111111111",
                "GeneratedAtUtc": "2026-12-15T12:00:00Z",
                "Tenant": {
                    "Status": "Available",
                    "DisplayName": "Example Directory",
                    "TenantId": "11111111-1111-4111-8111-111111111111",
                    "PrimaryDomain": "example.com",
                    "VerifiedDomains": ["example.com", "example.onmicrosoft.com"],
                },
                "Licensing": {
                    "Status": "Unavailable",
                    "FailureReason": "License inventory permission was not granted.",
                },
                "DirectoryRoles": {
                    "Status": "Available",
                    "Items": [{
                        "Name": "Global Administrator",
                        "UserAssignments": 2,
                        "GroupAssignments": 1,
                    }],
                },
                "Intune": {
                    "Status": "Available",
                    "CompliancePolicyCount": 4,
                    "DeviceConfigurationProfileCount": 5,
                },
                "Teams": {
                    "Status": "Available",
                    "TeamCount": 3,
                    "PublicTeamCount": 1,
                    "PrivateTeamCount": 2,
                    "OtherVisibilityTeamCount": 0,
                },
                "SharePoint": {
                    "Status": "Available",
                    "TotalSiteCount": 10,
                    "SiteCount": 8,
                    "OneDriveSiteCount": 2,
                    "UnclassifiedSiteCount": 0,
                },
                "Exchange": {
                    "Status": "Unavailable",
                    "FailureReason": "Exchange Online is not connected.",
                },
                "Azure": {
                    "Status": "Unavailable",
                    "FailureReason": "Azure PowerShell is not connected.",
                },
            },
        }
        snapshot.update(overrides)
        path = evidence / "tenant-snapshot.json"
        path.write_text(json.dumps(snapshot), encoding="utf-8")
        return path

    def run_import(self, snapshot, *extra, tenant_key="tenant.example"):
        return subprocess.run(
            [
                sys.executable,
                str(self.root / "scripts" / "discovery-to-markdown.py"),
                str(snapshot),
                "--tenant-key",
                tenant_key,
                "--project-root",
                str(self.root),
                *extra,
            ],
            capture_output=True,
            text=True,
        )

    def test_import_populates_managed_sections_and_preserves_assessor_notes(self):
        snapshot = self.write_snapshot()
        result = self.run_import(
            snapshot,
            "--evidence-link",
            "Evidence/run-1/collection-summary.md",
        )
        self.assertEqual(result.returncode, 0, result.stderr)

        discovery = self.root / "Brownfield" / "Tenants" / "tenant.example" / "Discovery"
        self.assertEqual(len(list(discovery.glob("*.md"))), 9)
        inventory_path = discovery / "01-Tenant-Inventory.md"
        inventory = inventory_path.read_text(encoding="utf-8")
        self.assertIn("Primary domain:** example.com", inventory)
        self.assertIn("[collection summary](Evidence/run-1/collection-summary.md)", inventory)
        self.assertIn("## Automated Discovery", inventory)
        self.assertIn("Tenant Discovery Profile Draft", (snapshot.parent / "tenant-profile-draft.md").read_text())
        self.assertIn(
            "Current-State and Gap Review Draft",
            (snapshot.parent / "assessment-refresh-review.md").read_text(),
        )
        self.assertTrue((snapshot.parent / "tenant-summary.json").is_file())
        self.assertTrue((snapshot.parent / "license-summary.csv").is_file())
        self.assertIn(
            "Domain,IsVerified,IsDefault",
            (snapshot.parent / "verified-domains.csv").read_text(),
        )
        current_state = (
            self.root
            / "Brownfield"
            / "Tenants"
            / "tenant.example"
            / "Assessments"
            / "Current-State-vs-Target-State.md"
        ).read_text(encoding="utf-8")
        self.assertIn("### Discovery Evidence Review", current_state)
        self.assertIn(
            "Organization: Example Directory; Primary domain: example.com; Verified domains: 2",
            current_state,
        )
        self.assertNotIn('{"Name": "Example Directory"', current_state)
        manifest = json.loads((snapshot.parent / "collection-manifest.json").read_text())
        self.assertTrue(
            any(item["Name"] == "user-summary.csv" for item in manifest["EvidenceFiles"])
        )

        manual_note = "\n## Assessor Notes\n\nValidated with the customer.\n"
        inventory_path.write_text(inventory + manual_note, encoding="utf-8")

        next_snapshot = self.write_snapshot(
            run_name="run-2",
            GeneratedAtUtc="2026-12-16T12:00:00Z",
        )
        result = self.run_import(next_snapshot)
        self.assertEqual(result.returncode, 0, result.stderr)
        refreshed = inventory_path.read_text(encoding="utf-8")
        self.assertIn("Validated with the customer.", refreshed)
        licensing = (discovery / "02-Licensing-Assessment.md").read_text(encoding="utf-8")
        self.assertIn("License inventory permission was not granted.", licensing)

    def test_import_fills_and_refreshes_marked_template_fields_only(self):
        snapshot = self.write_snapshot()
        data = json.loads(snapshot.read_text(encoding="utf-8"))
        data.update({
            "UserCount": 4,
            "EnabledMemberCount": 4,
            "LicensedUserCount": 3,
            "UnlicensedUserCount": 1,
            "EnabledGuestCount": 1,
            "RegistrationDetailsStatus": "Available",
            "MfaRegisteredCount": 1,
            "RegistrationDetailsUnavailableCount": 0,
            "ManagedDevices": {
                "Status": "Available",
                "DeviceRecordCount": 5,
                "WindowsDeviceRecordCount": 3,
                "OperatingSystemCounts": [
                    {"OperatingSystem": "Windows", "Count": 3},
                    {"OperatingSystem": "iOS", "Count": 1},
                    {"OperatingSystem": "Android", "Count": 1},
                ],
                "CompliantDeviceCount": 4,
                "NoncompliantDeviceCount": 1,
            },
            "SecureScore": {
                "Status": "Available",
                "CurrentScore": 44,
                "MaximumScore": 56,
            },
        })
        data["Discovery"]["Licensing"] = {
            "Status": "Available",
            "Items": [{
                "SkuPartNumber": "SPB",
                "Assigned": 2,
                "Available": 3,
                "CapabilityStatus": "Enabled",
            }],
        }
        snapshot.write_text(json.dumps(data), encoding="utf-8")

        result = self.run_import(snapshot)
        self.assertEqual(result.returncode, 0, result.stderr)
        discovery = self.root / "Brownfield" / "Tenants" / "tenant.example" / "Discovery"
        inventory_path = discovery / "01-Tenant-Inventory.md"
        inventory = inventory_path.read_text(encoding="utf-8")
        self.assertIn(
            "| Organization | <!-- DISCOVERY-FIELD:START --> Example Directory <!-- DISCOVERY-FIELD:END --> |",
            inventory,
        )
        self.assertIn("| Licensed Users | <!-- DISCOVERY-FIELD:START --> 3 ", inventory)
        self.assertIn("| Unlicensed Users | <!-- DISCOVERY-FIELD:START --> 1 ", inventory)
        self.assertIn("| Guest Users | <!-- DISCOVERY-FIELD:START --> 1 ", inventory)
        self.assertIn("| iOS Devices | <!-- DISCOVERY-FIELD:START --> 1 ", inventory)
        self.assertIn("| Assessor | |", inventory)

        licensing = (discovery / "02-Licensing-Assessment.md").read_text(encoding="utf-8")
        self.assertIn(
            "| Business Premium | <!-- DISCOVERY-FIELD:START --> 2 ",
            licensing,
        )
        identity = (discovery / "03-Identity-Assessment.md").read_text(encoding="utf-8")
        self.assertIn(
            "| Global Administrator | <!-- DISCOVERY-FIELD:START --> 3 ",
            identity,
        )
        self.assertIn(
            "| MFA Registration % | <!-- DISCOVERY-FIELD:START --> 25% (1/4) ",
            identity,
        )
        intune = (discovery / "04-Intune-Assessment.md").read_text(encoding="utf-8")
        self.assertIn("| Compliant Devices | <!-- DISCOVERY-FIELD:START --> 4 ", intune)
        security = (discovery / "05-Security-Assessment.md").read_text(encoding="utf-8")
        self.assertIn("| Secure Score | <!-- DISCOVERY-FIELD:START --> 44 of 56 ", security)

        inventory_path.write_text(
            inventory.replace("| Assessor | |", "| Assessor | Customer reviewer |"),
            encoding="utf-8",
        )
        next_snapshot = self.write_snapshot(run_name="run-2")
        next_data = json.loads(next_snapshot.read_text(encoding="utf-8"))
        next_data.update(data)
        next_data["EnabledGuestCount"] = 2
        next_data["Discovery"]["Tenant"]["DisplayName"] = "Updated Directory"
        next_data["Discovery"]["Licensing"]["Items"][0]["Assigned"] = 5
        next_data["Discovery"]["Licensing"]["Items"][0]["Available"] = 0
        next_snapshot.write_text(json.dumps(next_data), encoding="utf-8")

        result = self.run_import(next_snapshot)
        self.assertEqual(result.returncode, 0, result.stderr)
        refreshed_inventory = inventory_path.read_text(encoding="utf-8")
        self.assertIn("Updated Directory", refreshed_inventory)
        self.assertIn("| Guest Users | <!-- DISCOVERY-FIELD:START --> 2 ", refreshed_inventory)
        self.assertIn("| Assessor | Customer reviewer |", refreshed_inventory)
        refreshed_licensing = (discovery / "02-Licensing-Assessment.md").read_text(encoding="utf-8")
        self.assertIn(
            "| Business Premium | <!-- DISCOVERY-FIELD:START --> 5 ",
            refreshed_licensing,
        )

    def test_collection_reports_mark_unavailable_sources_without_zero_filling(self):
        snapshot = self.write_snapshot()
        evidence = snapshot.parent
        (evidence / "conditional-access-policies.json").write_text("[]\n", encoding="utf-8")
        (evidence / "collection-manifest.json").write_text(
            json.dumps(
                {
                    "PolicyExportsStatus": "Partially available",
                    "PolicyExportErrors": ["intune-compliance-policies.json: Forbidden"],
                    "IncludeDetailedData": False,
                    "DetailedExportsStatus": "Not requested",
                }
            ),
            encoding="utf-8",
        )
        result = self.run_import(snapshot)
        self.assertEqual(result.returncode, 0, result.stderr)

        summary = (evidence / "collection-summary.md").read_text(encoding="utf-8")
        self.assertIn("| Licensing | Unavailable |", summary)
        self.assertIn("| Exchange | Unavailable |", summary)
        manifest = json.loads((evidence / "collection-manifest.json").read_text())
        license_file = next(
            item for item in manifest["EvidenceFiles"]
            if item["Name"] == "license-summary.csv"
        )
        self.assertEqual(license_file["Status"], "Unavailable")
        self.assertEqual(license_file["RecordCount"], 0)
        policy_files = {item["Name"]: item for item in manifest["EvidenceFiles"]}
        self.assertEqual(policy_files["conditional-access-policies.json"]["Status"], "Available")
        self.assertEqual(policy_files["intune-compliance-policies.json"]["Status"], "Unavailable")
        self.assertNotIn("users-detailed.json", policy_files)
        self.assertEqual(
            (evidence / "license-summary.csv").read_text().splitlines(),
            [
                "SkuPartNumber,SkuId,AssignedUnits,ConsumedUnits,EnabledUnits,AvailableUnits,SuspendedUnits,AssignedUserCount,CapabilityStatus"
            ],
        )

    def test_collection_reports_include_aggregate_counts_and_review_prompts(self):
        snapshot = self.write_snapshot()
        data = json.loads(snapshot.read_text(encoding="utf-8"))
        data.update(
            {
                "UserCount": 4,
                "EnabledMemberCount": 3,
                "LicensedUserCount": 3,
                "UnlicensedUserCount": 1,
                "UserTypeStatusCounts": [
                    {"UserType": "Guest", "AccountEnabled": "Yes", "Count": 1},
                    {"UserType": "Member", "AccountEnabled": "Yes", "Count": 3},
                ],
                "AssignedSkuUserCounts": [
                    {"SkuId": "sku-business", "AssignedUserCount": 2}
                ],
                "ConditionalAccess": {
                    "Status": "Available",
                    "EnabledPolicyCount": 1,
                    "ReportOnlyPolicyCount": 2,
                    "DisabledPolicyCount": 3,
                },
                "RegistrationDetailsStatus": "Available",
                "MfaRegisteredCount": 2,
                "MfaCapableCount": 2,
                "MfaUnregisteredCount": 1,
                "RegistrationDetailsUnavailableCount": 0,
                "ManagedDevices": {
                    "Status": "Available",
                    "DeviceRecordCount": 3,
                    "NoncompliantDeviceCount": 1,
                    "OperatingSystemComplianceCounts": [
                        {
                            "OperatingSystem": "Windows",
                            "ComplianceState": "compliant",
                            "Count": 2,
                        },
                        {
                            "OperatingSystem": "Windows",
                            "ComplianceState": "noncompliant",
                            "Count": 1,
                        },
                    ],
                },
            }
        )
        data["Discovery"]["Licensing"] = {
            "Status": "Available",
            "Items": [
                {
                    "SkuPartNumber": "BUSINESS_PREMIUM",
                    "SkuId": "sku-business",
                    "Assigned": 3,
                    "ConsumedUnits": 3,
                    "EnabledUnits": 10,
                    "Available": 7,
                    "SuspendedUnits": 0,
                    "AssignedUserCount": 2,
                    "CapabilityStatus": "Enabled",
                }
            ],
        }
        snapshot.write_text(json.dumps(data), encoding="utf-8")

        result = self.run_import(snapshot)
        self.assertEqual(result.returncode, 0, result.stderr)

        evidence = snapshot.parent
        with (evidence / "user-summary.csv").open(newline="", encoding="utf-8") as handle:
            user_rows = list(csv.DictReader(handle))
        self.assertEqual(
            user_rows,
            [
                {"UserType": "Guest", "AccountEnabled": "Yes", "UserCount": "1"},
                {"UserType": "Member", "AccountEnabled": "Yes", "UserCount": "3"},
            ],
        )
        with (evidence / "license-summary.csv").open(newline="", encoding="utf-8") as handle:
            license_row = next(csv.DictReader(handle))
        self.assertEqual(license_row["AssignedUserCount"], "2")
        self.assertEqual(license_row["AvailableUnits"], "7")
        review = (evidence / "assessment-refresh-review.md").read_text(encoding="utf-8")
        self.assertIn("1 enabled member accounts were reported as not registered for MFA", review)
        self.assertIn("1 managed devices were reported as noncompliant", review)

    def test_unavailable_mfa_records_are_not_reported_as_zero_registrations(self):
        snapshot = self.write_snapshot()
        data = json.loads(snapshot.read_text(encoding="utf-8"))
        data.update({
            "EnabledMemberCount": 2,
            "RegistrationDetailsStatus": "Available",
            "MfaRegisteredCount": 0,
            "RegistrationDetailsUnavailableCount": 2,
        })
        snapshot.write_text(json.dumps(data), encoding="utf-8")

        result = self.run_import(snapshot)
        self.assertEqual(result.returncode, 0, result.stderr)
        identity = (
            self.root
            / "Brownfield"
            / "Tenants"
            / "tenant.example"
            / "Discovery"
            / "03-Identity-Assessment.md"
        ).read_text(encoding="utf-8")
        self.assertIn("Not available for 2 enabled member accounts", identity)
        self.assertNotIn("MFA registration:** 0 of 2", identity)

    def test_rejects_mismatched_tenant_and_unsafe_key_before_writing(self):
        snapshot = self.write_snapshot()
        data = json.loads(snapshot.read_text(encoding="utf-8"))
        data["Discovery"]["TenantId"] = "different-tenant"
        snapshot.write_text(json.dumps(data), encoding="utf-8")
        mismatch = self.run_import(snapshot)
        self.assertNotEqual(mismatch.returncode, 0)
        self.assertIn("Tenant ID mismatch", mismatch.stderr)
        self.assertFalse((self.root / "Brownfield" / "Tenants").exists())

        valid_snapshot = self.write_snapshot(run_name="run-2")
        unsafe_key = self.run_import(valid_snapshot, tenant_key="../../outside")
        self.assertNotEqual(unsafe_key.returncode, 0)
        self.assertIn("path separators", unsafe_key.stderr)
        self.assertFalse((self.root / "Brownfield" / "Tenants").exists())

    def test_rejects_inconsistent_license_counts(self):
        snapshot = self.write_snapshot()
        data = json.loads(snapshot.read_text(encoding="utf-8"))
        data.update({
            "UserCount": 4,
            "LicensedUserCount": 3,
            "UnlicensedUserCount": 2,
        })
        snapshot.write_text(json.dumps(data), encoding="utf-8")
        result = self.run_import(snapshot)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Inconsistent discovery license counts", result.stderr)

    def test_rejects_evidence_links_that_escape_discovery_folder(self):
        snapshot = self.write_snapshot()
        result = self.run_import(snapshot, "--evidence-link", "../../outside.md")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("safe path relative", result.stderr)
        self.assertFalse((self.root / "Brownfield" / "Tenants").exists())

    def test_supports_a_separate_local_tenant_root(self):
        snapshot = self.write_snapshot()
        tenant_root = self.root / "restricted-evidence"
        result = self.run_import(snapshot, "--tenant-root", str(tenant_root))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(
            (tenant_root / "tenant.example" / "Discovery" / "01-Tenant-Inventory.md").is_file()
        )
        self.assertFalse((self.root / "Brownfield" / "Tenants").exists())


if __name__ == "__main__":
    unittest.main()
