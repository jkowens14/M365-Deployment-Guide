import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from risk_register import load_risk_register


class MaesterImportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        scripts = self.root / "scripts"
        scripts.mkdir()
        shutil.copy(
            ROOT / "scripts" / "maester-to-markdown.py",
            scripts / "maester-to-markdown.py",
        )
        shutil.copy(
            ROOT / "scripts" / "priority_summary.py",
            scripts / "priority_summary.py",
        )
        shutil.copy(
            ROOT / "scripts" / "risk_register.py",
            scripts / "risk_register.py",
        )
        shutil.copy(
            ROOT / "scripts" / "discovery_assessment.py",
            scripts / "discovery_assessment.py",
        )
        shutil.copy(
            ROOT / "scripts" / "discovery_reports.py",
            scripts / "discovery_reports.py",
        )
        shutil.copy(
            ROOT / "scripts" / "apply_discovery_review.py",
            scripts / "apply_discovery_review.py",
        )
        for source, relative in (
            ("Brownfield/Current-State-vs-Target-State.md", "Brownfield/Current-State-vs-Target-State.md"),
            ("Brownfield/Risk-Register/Risk-Register.md", "Brownfield/Risk-Register/Risk-Register.md"),
            ("Brownfield/Remediation-Roadmap/Remediation-Tracker.md", "Brownfield/Remediation-Roadmap/Remediation-Tracker.md"),
        ):
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / source, target)
        shutil.copytree(
            ROOT / "Brownfield" / "Discovery",
            self.root / "Brownfield" / "Discovery",
        )
        self.results = self.root / "test-results"
        self.results.mkdir()
        self.tenant = (
            self.root
            / "Brownfield"
            / "Tenants"
            / "tenant.example"
            / "Assessments"
        )

    def tearDown(self):
        self.temp.cleanup()

    def write_report(self, filename, executed, statuses):
        tests = []
        for test_id, status, severity, title in statuses:
            tests.append({
                "Id": test_id,
                "Title": title,
                "Name": f"{test_id}: {title}",
                "Severity": severity,
                "Result": status,
                "Block": "Entra ID",
                "HelpUrl": f"https://example.test/{test_id}",
            })
        report = {
            "TenantName": "Example Directory",
            "ExecutedAt": executed,
            "CurrentVersion": {"Major": 3, "Minor": 0, "Build": 0},
            "TenantContext": {"PrimaryDomain": "tenant.example"},
            "Tests": tests,
        }
        path = self.results / filename
        path.write_text(json.dumps(report), encoding="utf-8")
        return path

    def write_tenant_snapshot(self, report_path, **overrides):
        summary = {
            "SchemaVersion": 1,
            "TenantId": "11111111-1111-4111-8111-111111111111",
            "GeneratedAtUtc": "2026-05-01T12:05:00.1234567+00:00",
            "Population": "Enabled member users",
            "EnabledMemberCount": 4,
            "EnabledGuestCount": 1,
            "DisabledAccountCount": 1,
            "Domains": {
                "Status": "Available",
                "VerifiedDomainCount": 2,
                "DefaultDomainCount": 1,
                "FailureReason": None,
            },
            "ConditionalAccess": {
                "EnabledPolicyCount": 4,
                "ReportOnlyPolicyCount": 1,
                "DisabledPolicyCount": 2,
            },
            "RegistrationDetailsStatus": "Available",
            "RegistrationDetailsFailureReason": None,
            "MfaRegisteredCount": 2,
            "MfaCapableCount": 3,
            "MfaUnregisteredCount": 1,
            "RegistrationDetailsUnavailableCount": 1,
            "EnabledMfaPolicyCount": 2,
            "MfaPolicyTargetedMemberCount": 3,
            "MfaPolicyNotTargetedMemberCount": 1,
            "EnabledAuthenticationStrengthPolicyCountNotCounted": 1,
            "ManagedDevices": {
                "Status": "Available",
                "DeviceRecordCount": 4,
                "WindowsDeviceRecordCount": 3,
                "CompliantDeviceCount": 1,
                "NoncompliantDeviceCount": 1,
                "OtherComplianceStateDeviceCount": 2,
                "EncryptedDeviceCount": 2,
                "UnencryptedDeviceCount": 1,
                "EncryptionStateUnavailableDeviceCount": 1,
                "FailureReason": None,
            },
            "SecureScore": {
                "Status": "Available",
                "CurrentScore": 62,
                "MaximumScore": 100,
                "CapturedAtUtc": "2026-05-01T12:00:00Z",
                "FailureReason": None,
            },
            "Teams": {"Status": "Available", "TeamCount": 2, "FailureReason": None},
        }
        summary.update(overrides)
        path = report_path.with_name(f"{report_path.stem}-tenant-snapshot.json")
        path.write_text(json.dumps(summary), encoding="utf-8")
        return path

    def import_report(self, report=None):
        command = [sys.executable, str(self.root / "scripts" / "maester-to-markdown.py")]
        if report:
            command.append(str(report))
        return subprocess.run(
            command,
            cwd=self.root,
            capture_output=True,
            text=True,
        )

    def run_import(self, report=None):
        result = self.import_report(report)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_tenant_snapshot_populates_current_state_and_is_archived(self):
        report = self.write_report(
            "TestResults-account-counts.json",
            "2026-05-01T12:00:00+00:00",
            [("MT.0101", "Failed", "High", "MFA enforcement for users")],
        )
        summary_path = self.write_tenant_snapshot(report)

        self.run_import()

        matrix = (self.tenant / "Current-State-vs-Target-State.md").read_text(
            encoding="utf-8"
        )
        self.assertIn(
            "2 of 4 enabled member accounts (50%) are registered for MFA; "
            "1 account is reported as not registered, and 1 account has no registration status",
            matrix,
        )
        self.assertIn(
            "There are 2 enabled Conditional Access policies with an explicit MFA "
            "requirement. They target 3 of 4 enabled member accounts (75%)",
            matrix,
        )
        self.assertIn(
            "[View the account counts](../Results/2026-05-01_120000/"
            "TestResults-account-counts-tenant-snapshot.json)",
            matrix,
        )
        self.assertIn("1 enabled policy using an authentication strength", matrix)
        self.assertIn("### Discovery Evidence Review", matrix)
        self.assertIn(
            "Organization: Example Directory; Primary domain: tenant.example; Verified domains: 2",
            matrix,
        )
        self.assertNotIn('{"Name": "Example Directory"', matrix)
        archived_summary = (
            self.root
            / "Brownfield"
            / "Tenants"
            / "tenant.example"
            / "Results"
            / "2026-05-01_120000"
            / summary_path.name
        )
        self.assertEqual(json.loads(archived_summary.read_text()), json.loads(summary_path.read_text()))
        archived_review = archived_summary.parent / "assessment-refresh-review.md"
        self.assertTrue(archived_review.is_file())
        self.assertTrue((archived_summary.parent / "backups").is_dir())

        self.write_tenant_snapshot(
            report,
            GeneratedAtUtc="2026-05-02T12:05:00+00:00",
            MfaRegisteredCount=3,
            MfaUnregisteredCount=0,
        )
        self.run_import()

        refreshed = (self.tenant / "Current-State-vs-Target-State.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("On 2026-05-02", refreshed)
        self.assertIn("3 of 4 enabled member accounts (75%) are registered for MFA", refreshed)
        self.assertNotIn(
            "On 2026-05-01, the directory lists",
            refreshed,
        )

    def test_import_generates_tenant_discovery_docs_and_preserves_manual_notes(self):
        report = self.write_report(
            "TestResults-discovery.json",
            "2026-05-01T12:00:00+00:00",
            [("MT.0101", "Failed", "High", "MFA enforcement for users")],
        )
        discovery = {
            "SchemaVersion": 1,
            "TenantId": "11111111-1111-4111-8111-111111111111",
            "GeneratedAtUtc": "2026-05-01T12:05:00+00:00",
            "Tenant": {
                "Status": "Available",
                "DisplayName": "Example Directory",
                "TenantId": "11111111-1111-4111-8111-111111111111",
                "VerifiedDomains": ["tenant.example"],
            },
            "Licensing": {
                "Status": "Available",
                "Items": [{
                    "SkuPartNumber": "O365_BUSINESS_PREMIUM",
                    "Assigned": 12,
                    "Available": 3,
                    "CapabilityStatus": "Enabled",
                }],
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
                "Status": "Available",
                "UserMailboxCount": 10,
                "SharedMailboxCount": 2,
                "ResourceMailboxCount": 1,
            },
            "Azure": {
                "Status": "Available",
                "SubscriptionCount": 2,
                "ResourceCount": 4,
                "ResourceTypeCounts": [{"ResourceType": "Microsoft.Compute/virtualMachines", "Count": 4}],
            },
        }
        self.write_tenant_snapshot(report, Discovery=discovery)

        self.run_import(report)

        discovery_dir = self.root / "Brownfield" / "Tenants" / "tenant.example" / "Discovery"
        self.assertEqual(len(list(discovery_dir.glob("*.md"))), 9)
        inventory = (discovery_dir / "01-Tenant-Inventory.md").read_text(encoding="utf-8")
        licensing = (discovery_dir / "02-Licensing-Assessment.md").read_text(encoding="utf-8")
        roles = (discovery_dir / "03-Identity-Assessment.md").read_text(encoding="utf-8")
        self.assertIn("Example Directory", inventory)
        self.assertIn("12 | 3 | Enabled", licensing)
        self.assertIn("Global Administrator", roles)

        manual_note = "\n## Assessor Notes\n\nValidated with the customer.\n"
        (discovery_dir / "01-Tenant-Inventory.md").write_text(
            inventory + manual_note,
            encoding="utf-8",
        )
        discovery["Licensing"]["Items"][0]["Assigned"] = 13
        self.write_tenant_snapshot(report, Discovery=discovery)
        self.run_import(report)

        refreshed_inventory = (
            discovery_dir / "01-Tenant-Inventory.md"
        ).read_text(encoding="utf-8")
        refreshed_licensing = (
            discovery_dir / "02-Licensing-Assessment.md"
        ).read_text(encoding="utf-8")
        self.assertIn("Validated with the customer.", refreshed_inventory)
        self.assertIn("13 | 3 | Enabled", refreshed_licensing)

    def test_import_accepts_variable_fractional_seconds_in_executed_at(self):
        for filename, executed in (
            ("TestResults-four-digit-fraction.json", "2026-05-01T12:00:00.2011-05:00"),
            ("TestResults-long-fraction.json", "2026-05-02T12:00:00.123456789Z"),
        ):
            with self.subTest(executed=executed):
                report = self.write_report(filename, executed, [])
                self.run_import(report)

    def test_invalid_tenant_snapshot_fails_import(self):
        report = self.write_report(
            "TestResults-invalid-mfa-coverage.json",
            "2026-05-01T12:00:00+00:00",
            [("MT.0101", "Failed", "High", "MFA enforcement for users")],
        )
        self.write_tenant_snapshot(report, MfaRegisteredCount=5)

        result = self.import_report(report)

        self.assertEqual(result.returncode, 1)
        self.assertIn("Inconsistent MFA registration counts", result.stderr)

    def test_inconsistent_available_inventory_fails_import(self):
        report = self.write_report(
            "TestResults-invalid-inventory.json",
            "2026-05-01T12:00:00+00:00",
            [("MT.0101", "Failed", "High", "MFA enforcement for users")],
        )
        self.write_tenant_snapshot(
            report,
            ManagedDevices={
                "Status": "Available",
                "DeviceRecordCount": 4,
                "WindowsDeviceRecordCount": 3,
                "CompliantDeviceCount": 1,
                "NoncompliantDeviceCount": 1,
                "OtherComplianceStateDeviceCount": 1,
                "EncryptedDeviceCount": 2,
                "UnencryptedDeviceCount": 1,
                "EncryptionStateUnavailableDeviceCount": 1,
            },
        )

        result = self.import_report(report)

        self.assertEqual(result.returncode, 1)
        self.assertIn("Inconsistent managed-device counts", result.stderr)

    def test_unavailable_tenant_snapshot_does_not_block_import(self):
        report = self.write_report(
            "TestResults-unavailable-mfa.json",
            "2026-05-01T12:00:00+00:00",
            [("MT.0101", "Failed", "High", "MFA enforcement for users")],
        )
        summary_path = self.write_tenant_snapshot(
            report,
            Status="Unavailable",
            FailureReason=(
                "Microsoft Graph returned Forbidden. Verify AuditLog.Read.All admin consent."
            ),
        )
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        for field in (
            "EnabledMemberCount",
            "MfaRegisteredCount",
            "MfaCapableCount",
            "MfaUnregisteredCount",
            "RegistrationDetailsUnavailableCount",
            "EnabledMfaPolicyCount",
            "MfaPolicyTargetedMemberCount",
            "MfaPolicyNotTargetedMemberCount",
            "EnabledAuthenticationStrengthPolicyCountNotCounted",
        ):
            summary.pop(field)
        summary_path.write_text(json.dumps(summary), encoding="utf-8")

        self.run_import(report)

        matrix = (self.tenant / "Current-State-vs-Target-State.md").read_text(
            encoding="utf-8"
        )
        self.assertIn(
            "the automated account and MFA information could not be collected: "
            "Microsoft Graph returned Forbidden.",
            matrix,
        )
        self.assertIn("Maester test observation: Maester-observed", matrix)
        self.assertIn("Failed tests: MT.0101", matrix)

    def test_unavailable_registration_still_renders_policy_target_counts(self):
        report = self.write_report(
            "TestResults-registration-unavailable.json",
            "2026-05-01T12:00:00+00:00",
            [("MT.0101", "Failed", "High", "MFA enforcement for users")],
        )
        self.write_tenant_snapshot(
            report,
            RegistrationDetailsStatus="Unavailable",
            RegistrationDetailsFailureReason=(
                "MFA registration report requires an Entra ID P1 or P2 license."
            ),
            MfaRegisteredCount=None,
            MfaCapableCount=None,
            MfaUnregisteredCount=None,
            RegistrationDetailsUnavailableCount=4,
        )

        self.run_import(report)

        matrix = (self.tenant / "Current-State-vs-Target-State.md").read_text(
            encoding="utf-8"
        )
        self.assertIn(
            "MFA registration could not be checked for 4 enabled member accounts. "
            "The report is unavailable with the tenant's current license or permissions. "
            "Details: MFA registration report requires an Entra ID P1 or P2 license.",
            matrix,
        )
        self.assertIn(
            "There are 2 enabled Conditional Access policies with an explicit MFA "
            "requirement. They target 3 of 4 enabled member accounts (75%)",
            matrix,
        )

    def test_unavailable_conditional_access_does_not_render_zero_policy_counts(self):
        report = self.write_report(
            "TestResults-conditional-access-unavailable.json",
            "2026-05-01T12:00:00+00:00",
            [("MT.0101", "Failed", "High", "MFA enforcement for users")],
        )
        self.write_tenant_snapshot(
            report,
            ConditionalAccess={
                "Status": "Unavailable",
                "EnabledPolicyCount": None,
                "ReportOnlyPolicyCount": None,
                "DisabledPolicyCount": None,
                "FailureReason": "Microsoft Graph could not return Conditional Access policy details.",
            },
            EnabledMfaPolicyCount=None,
            MfaPolicyTargetedMemberCount=None,
            MfaPolicyNotTargetedMemberCount=None,
            EnabledAuthenticationStrengthPolicyCountNotCounted=None,
        )

        self.run_import(report)

        matrix = (self.tenant / "Current-State-vs-Target-State.md").read_text(
            encoding="utf-8"
        )
        self.assertIn(
            "Conditional Access policy targeting could not be collected: "
            "Microsoft Graph could not return Conditional Access policy details.",
            matrix,
        )
        self.assertNotIn("There are 0 enabled Conditional Access policies", matrix)

    def test_discovers_reports_inside_date_folders(self):
        report = self.write_report(
            "TestResults-nested.json",
            "2026-03-04T10:00:00.1234567+00:00",
            [("MT.0001", "Failed", "High", "First control")],
        )
        dated_folder = self.results / "2026-03-04_100000"
        dated_folder.mkdir()
        nested_report = dated_folder / report.name
        report.rename(nested_report)

        self.run_import()

        self.assertTrue((self.tenant / "Current-State-vs-Target-State.md").exists())

    def test_import_fills_blank_reference_targets_but_preserves_custom_target(self):
        report = self.write_report(
            "TestResults-reference-targets.json",
            "2026-05-03T12:00:00+00:00",
            [("MT.0001", "Passed", "Info", "Generic tenant check")],
        )
        self.write_tenant_snapshot(report)
        current_state = self.tenant / "Current-State-vs-Target-State.md"
        current_state.parent.mkdir(parents=True, exist_ok=True)
        template = (
            self.root / "Brownfield" / "Current-State-vs-Target-State.md"
        ).read_text(encoding="utf-8")
        for area in ("Identity", "Endpoint Management", "Security", "Collaboration"):
            pattern = re.compile(
                rf"(# {re.escape(area)}\n.*?## Target State\n)(.*?)(?=\n## Gap\n)",
                re.DOTALL,
            )
            template, count = pattern.subn(r"\1\n-\n", template, count=1)
            self.assertEqual(count, 1, area)
        identity_pattern = re.compile(
            r"(# Identity\n.*?## Target State\n)(.*?)(?=\n## Gap\n)",
            re.DOTALL,
        )
        template, count = identity_pattern.subn(
            r"\1\nTenant-approved identity target.\n",
            template,
            count=1,
        )
        self.assertEqual(count, 1)
        template, count = re.subn(
            r"(# Endpoint Management\n\n## Current State\n)\n-\n",
            r"\1\nReviewer note: verify device scope before assessment.\n",
            template,
            count=1,
        )
        self.assertEqual(count, 1)
        current_state.write_text(template, encoding="utf-8")

        self.run_import(report)

        updated = current_state.read_text(encoding="utf-8")
        self.assertIn("Tenant-approved identity target.", updated)
        self.assertIn(
            "Intune is the active MDM authority and all in-scope managed Windows devices",
            updated,
        )
        self.assertIn(
            "Microsoft Defender for Business is licensed and deployed",
            updated,
        )
        self.assertIn(
            "Exchange Online mail flow is validated for internal and external delivery",
            updated,
        )
        self.assertIn(
            "Reference target: the approved Greenfield Microsoft 365 Business Premium",
            updated,
        )
        self.assertIn(
            "On 2026-05-01, the directory lists 4 enabled member accounts, "
            "1 enabled guest account, and 1 disabled account. 2 domains are verified, "
            "and 1 is set as the default",
            updated,
        )
        self.assertIn(
            "On 2026-05-01, Intune lists 4 managed device records, including 3 "
            "Windows devices. The reported compliance status is compliant for "
            "1 record, noncompliant for 1, and unknown or other for 2.",
            updated,
        )
        self.assertIn(
            "Reviewer note: verify device scope before assessment.",
            updated,
        )
        self.assertIn("Microsoft's security posture score is 62 out of 100", updated)
        self.assertIn("2 Microsoft 365 groups are connected to Teams", updated)
        self.assertIn(
            "Maester reported on 1 identity-related check: 1 passed",
            updated,
        )

    def test_gap_matrix_current_state_includes_maester_results_and_preserves_review(self):
        template = self.root / "Brownfield" / "Current-State-vs-Target-State.md"
        lines = template.read_text(encoding="utf-8").splitlines()
        matrix_start = next(
            index for index, line in enumerate(lines) if line.strip() == "# Gap Matrix"
        )
        table_started = False
        table_row = 0
        for index in range(matrix_start + 1, len(lines)):
            if not lines[index].strip().startswith("|"):
                if table_started:
                    break
                continue
            table_started = True
            cells = [
                cell.strip()
                for cell in lines[index].strip().strip("|").split("|")
            ]
            if table_row == 0:
                cells.append("Maester Evidence (automated)")
            elif table_row == 1:
                cells.append("---")
            elif cells[0] == "MFA":
                cells.append("Old generated evidence")
            else:
                cells.append("")
            lines[index] = "| " + " | ".join(cells) + " |"
            table_row += 1
        template.write_text(
            "\n".join(lines).replace(
                "| MFA |  | Require MFA for all users; exclude emergency accounts only where needed |  |  | Old generated evidence |",
                "| MFA | 90% verified | Require MFA for all users; exclude emergency accounts only where needed | 10% gap | P2 | Old generated evidence |",
            ) + "\n",
            encoding="utf-8",
        )
        self.assertIn("90% verified", template.read_text(encoding="utf-8"))
        report = self.write_report(
            "TestResults-gap-matrix.json",
            "2026-05-01T12:00:00+00:00",
            [
                ("MT.0101", "Failed", "High", "MFA enforcement for users"),
                ("MT.0102", "Passed", "Medium", "Emergency access accounts"),
                ("MT.0103", "Error", "Critical", "Conditional Access policy"),
                ("MT.0104", "Investigate", "Medium", "BitLocker encryption policy"),
                ("MT.0105", "Passed", "Low", "Generic tenant configuration"),
            ],
        )
        self.run_import(report)

        matrix = (self.tenant / "Current-State-vs-Target-State.md").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("Maester Evidence (automated)", matrix)
        self.assertNotIn("Old generated evidence", matrix)
        self.assertIn(
            "| MFA | 90% verified; <!-- MAESTER-CURRENT-STATE:START -->"
            "Maester-observed (2026-05-01): Failed: 1; "
            "Failed tests: MT.0101; failed or investigate results require verification. "
            "[Source report](../Results/",
            matrix,
        )
        self.assertIn(
            "Break Glass Accounts | <!-- MAESTER-CURRENT-STATE:START -->"
            "Maester-observed (2026-05-01): Passed: 1; "
            "passing tests do not prove full coverage.",
            matrix,
        )
        self.assertIn("Error tests: MT.0103", matrix)
        self.assertIn("Investigate tests: MT.0104", matrix)
        self.assertIn("[Source report](../Results/", matrix)
        self.assertIn("TestResults-gap-matrix.json)", matrix)
        self.assertIn(
            "Dated Maester observations in Current State",
            matrix,
        )

        later_report = self.write_report(
            "TestResults-gap-matrix-later.json",
            "2026-05-02T12:00:00+00:00",
            [("MT.0201", "Passed", "Low", "Generic tenant configuration")],
        )
        self.run_import(later_report)
        updated_matrix = (self.tenant / "Current-State-vs-Target-State.md").read_text(
            encoding="utf-8"
        )
        self.assertIn(
            "| MFA | 90% verified | Require MFA for all users; exclude emergency accounts only where needed | 10% gap | P2 |",
            updated_matrix,
        )
        self.assertNotIn("Failed: MT.0101", updated_matrix)
        self.assertNotIn("Maester-observed (2026-05-01)", updated_matrix)

    def test_dashboard_updates_tracker_fields_and_summary(self):
        report = self.write_report(
            "TestResults-dashboard.json",
            "2026-04-05T10:00:00+00:00",
            [("MT.0001", "Failed", "High", "First control")],
        )
        self.run_import(report)

        spec = importlib.util.spec_from_file_location(
            "remediation_dashboard",
            ROOT / "scripts" / "remediation-dashboard.py",
        )
        dashboard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(dashboard)
        tracker = self.tenant / "Remediation-Tracker.md"

        items = dashboard.save_item(
            tracker,
            "MT.0001",
            {
                "category": "Azure",
                "priority": "P3",
                "owner": "Operations",
                "status": "Complete",
                "targetDate": "2026-05-01",
                "evidence": "[Evidence](../Evidence/REM-MAE-MT-0001/test.png)",
            },
        )

        content = tracker.read_text(encoding="utf-8")
        self.assertEqual(items[0]["owner"], "Operations")
        self.assertEqual(items[0]["category"], "Azure")
        self.assertEqual(items[0]["categorySource"], "Manual")
        self.assertEqual(items[0]["status"], "Complete")
        self.assertEqual(items[0]["priority"], "P3")
        self.assertEqual(items[0]["targetDate"], "2026-05-01")
        self.assertIn("| P3 | 1 | 0 | 0 | 0 | 1 |", content)
        self.assertIn("[Evidence](../Evidence/REM-MAE-MT-0001/test.png)", content)
        assessment = (self.tenant / "Current-State-vs-Target-State.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("| Identity | 0 | 0 | 0 |", assessment)
        self.assertIn("| Azure | 0 | 1 | 1 |", assessment)
        self.assertIn("| P1 | 0 | 0 | 0 |", assessment)
        self.assertIn("| P2 | 0 | 0 | 0 |", assessment)
        self.assertIn("| P3 | 0 | 1 | 1 |", assessment)

        tracker.write_text(
            content.replace("| Operations | Complete |", "| Operations | Closed |", 1),
            encoding="utf-8",
        )
        closed_items = dashboard.save_item(
            tracker,
            "MT.0001",
            {"owner": "Operations"},
        )
        self.assertEqual(closed_items[0]["status"], "Closed")
        assessment = (self.tenant / "Current-State-vs-Target-State.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("| Azure | 0 | 1 | 1 |", assessment)

        reopened_items = dashboard.save_item(
            tracker,
            "MT.0001",
            {"status": "Validation Pending"},
        )
        self.assertEqual(reopened_items[0]["status"], "Validation Pending")
        assessment = (self.tenant / "Current-State-vs-Target-State.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("| Azure | 1 | 0 | 1 |", assessment)
        self.assertIn("Validation Pending—count as open", assessment)

        self.run_import(report)
        updated_tracker = tracker.read_text(encoding="utf-8")
        self.assertIn(
            "| First control | Azure | Manual | P3 | Operations | Validation Pending |",
            updated_tracker,
        )

    def test_import_generates_totals_for_each_assigned_priority(self):
        report = self.write_report(
            "TestResults-priority-totals.json",
            "2026-04-04T10:00:00+00:00",
            [
                ("MT.0001", "Failed", "High", "High finding"),
                ("MT.0002", "Failed", "Medium", "Medium finding"),
                ("MT.0003", "Investigate", "Low", "Low finding"),
                ("MT.0004", "Failed", "Info", "Informational finding"),
            ],
        )
        self.run_import(report)

        assessment = (self.tenant / "Current-State-vs-Target-State.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("| P1 | 1 | 0 | 1 |", assessment)
        self.assertIn("| P2 | 1 | 0 | 1 |", assessment)
        self.assertIn("| P3 | 1 | 0 | 1 |", assessment)
        self.assertIn("| P4 | 1 | 0 | 1 |", assessment)
        self.assertNotIn("P1 / P2 / P3 / P4", assessment)

    def test_import_summarizes_clear_area_matches(self):
        report = self.write_report(
            "TestResults-area-totals.json",
            "2026-04-04T11:00:00+00:00",
            [
                ("MT.0001", "Failed", "High", "MFA authentication"),
                ("MT.0002", "Failed", "Medium", "BitLocker configuration"),
                ("MT.0003", "Investigate", "Low", "Secure Score posture"),
                ("MT.0004", "Failed", "Info", "Teams governance"),
                ("MT.0005", "Failed", "High", "Device security baseline"),
            ],
        )
        self.run_import(report)

        tracker = (self.tenant / "Remediation-Tracker.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("| MFA authentication | Identity | Automatic | P1 |", tracker)
        self.assertIn(
            "| BitLocker configuration | Endpoint Management | Automatic | P2 |",
            tracker,
        )
        self.assertIn("| Secure Score posture | Security | Automatic | P3 |", tracker)
        self.assertIn("| Teams governance | Collaboration | Automatic | P4 |", tracker)
        self.assertIn(
            "| Device security baseline | Unassigned / Other | Automatic | P1 |",
            tracker,
        )
        assessment = (self.tenant / "Current-State-vs-Target-State.md").read_text(
            encoding="utf-8"
        )
        for area in ("Identity", "Endpoint Management", "Security", "Collaboration"):
            self.assertIn(f"| {area} | 1 | 0 | 1 |", assessment)
        self.assertIn("| Unassigned / Other | 1 | 0 | 1 |", assessment)

    def test_import_removes_only_default_priority_placeholders(self):
        assessment_path = self.tenant / "Current-State-vs-Target-State.md"
        assessment_path.parent.mkdir(parents=True, exist_ok=True)
        template = (
            ROOT / "Brownfield" / "Current-State-vs-Target-State.md"
        ).read_text(encoding="utf-8")
        template = template.replace(
            "## Gap\n\n-\n\n---",
            "## Gap\n\n-\n\n## Priority\n\nP2 - custom decision\n\n---",
            1,
        )
        template = template.replace(
            "# Endpoint Management",
            "## Priority\n\nP1 / P2 / P3 / P4\n\n---\n\n# Endpoint Management",
            1,
        )
        assessment_path.write_text(template, encoding="utf-8")

        report = self.write_report(
            "TestResults-priority-migration.json",
            "2026-04-04T10:00:00+00:00",
            [("MT.0001", "Failed", "High", "Priority migration finding")],
        )
        self.run_import(report)

        updated = assessment_path.read_text(encoding="utf-8")
        self.assertIn("P2 - custom decision", updated)
        self.assertNotIn("P1 / P2 / P3 / P4", updated)

    def test_dashboard_upload_saves_file_and_adds_tracker_link(self):
        report = self.write_report(
            "TestResults-upload.json",
            "2026-04-06T10:00:00+00:00",
            [("MT.0001", "Failed", "High", "First control")],
        )
        self.run_import(report)

        spec = importlib.util.spec_from_file_location(
            "remediation_dashboard_upload",
            ROOT / "scripts" / "remediation-dashboard.py",
        )
        dashboard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(dashboard)
        tracker = self.tenant / "Remediation-Tracker.md"

        dashboard.save_evidence(tracker, "MT.0001", "../../validation.png", b"evidence")

        evidence_file = (
            self.tenant.parent
            / "Evidence"
            / "REM-MAE-MT-0001"
            / "validation.png"
        )
        self.assertEqual(evidence_file.read_bytes(), b"evidence")
        self.assertIn(
            "[validation.png](../Evidence/REM-MAE-MT-0001/validation.png)",
            tracker.read_text(encoding="utf-8"),
        )

        dashboard.save_evidence(tracker, "MT.0001", "validation.png", b"second")
        self.assertEqual(
            (evidence_file.parent / "validation-2.png").read_bytes(),
            b"second",
        )
        with self.assertRaisesRegex(ValueError, "8 MB or smaller"):
            dashboard.save_evidence(
                tracker,
                "MT.0001",
                "too-large.png",
                b"x" * (dashboard.MAX_UPLOAD_BYTES + 1),
            )

    def test_dashboard_evidence_endpoint_accepts_multipart_upload(self):
        report = self.write_report(
            "TestResults-http-upload.json",
            "2026-04-07T10:00:00+00:00",
            [("MT.0001", "Failed", "High", "First control")],
        )
        self.run_import(report)

        spec = importlib.util.spec_from_file_location(
            "remediation_dashboard_http_upload",
            ROOT / "scripts" / "remediation-dashboard.py",
        )
        dashboard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(dashboard)
        tracker = self.tenant / "Remediation-Tracker.md"
        server = dashboard.DashboardServer(("127.0.0.1", 0), None)
        server.RequestHandlerClass = dashboard.make_handler(
            tracker,
            server.server_port,
        )
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            boundary = "test-boundary"
            body = (
                f"--{boundary}\r\n"
                'Content-Disposition: form-data; name="file"; filename="capture.png"\r\n'
                "Content-Type: image/png\r\n\r\n"
            ).encode() + b"image bytes" + f"\r\n--{boundary}--\r\n".encode()
            request = Request(
                f"http://127.0.0.1:{server.server_port}/api/evidence?testId=MT.0001",
                data=body,
                headers={
                    "Content-Type": f"multipart/form-data; boundary={boundary}",
                    "Origin": f"http://127.0.0.1:{server.server_port}",
                },
                method="POST",
            )
            with urlopen(request) as response:
                self.assertEqual(response.status, 200)

            evidence_file = (
                self.tenant.parent
                / "Evidence"
                / "REM-MAE-MT-0001"
                / "capture.png"
            )
            self.assertEqual(evidence_file.read_bytes(), b"image bytes")
        finally:
            server.shutdown()
            server.server_close()
            thread.join()

    def test_dashboard_renders_fenced_code_in_numbered_lists(self):
        spec = importlib.util.spec_from_file_location(
            "remediation_dashboard_markdown",
            ROOT / "scripts" / "remediation-dashboard.py",
        )
        dashboard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(dashboard)
        source = ROOT / "Greenfield" / "Docs" / "02-Implementation-Guide" / "Volume-1-Foundation-and-Identity.md"
        procedure = source.read_text(encoding="utf-8").split("### Procedure", 1)[1].split("### Validation", 1)[0]
        rendered = dashboard.render_markdown(procedure, source)

        self.assertEqual(rendered.count("<ol>"), 1)
        self.assertEqual(rendered.count("<li>"), 5)
        self.assertIn('<pre><code class="language-text">https://setup.microsoft.com</code></pre>', rendered)
        self.assertIn('<pre><code class="language-text">Create Account</code></pre>', rendered)
        self.assertNotIn("```", rendered)
        self.assertRegex(rendered, r"(?s)<li>.*?Browse to:.*?<pre>.*?</pre></li>")

        nested = dashboard.render_markdown(
            "4. Parent\n\n   - Child\n\n     ```mermaid\n"
            "     flowchart A --&gt; B\n     ```\n\n5. Next\n\n"
            "   ````text\n   ```\n   <tag>\n   ````\n\nAfter list.",
            source,
        )
        self.assertIn('<ol start="4">', nested)
        self.assertIn("<ul>", nested)
        self.assertIn('<code class="language-mermaid">flowchart A --&amp;gt; B</code>', nested)
        self.assertIn('<code class="language-text">```\n&lt;tag&gt;</code>', nested)
        self.assertIn("</ol>\n<p>After list.</p>", nested)

    def test_dashboard_document_navigation_and_reader_endpoints(self):
        report = self.write_report(
            "TestResults-docs.json",
            "2026-04-08T10:00:00+00:00",
            [("MT.0001", "Failed", "High", "First control")],
        )
        self.run_import(report)

        spec = importlib.util.spec_from_file_location(
            "remediation_dashboard_docs",
            ROOT / "scripts" / "remediation-dashboard.py",
        )
        dashboard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(dashboard)
        source = ROOT / "Brownfield" / "Assessment-Framework" / "README.md"
        rendered = dashboard.render_markdown(
            "# Safe title\n\n<script>alert(1)</script>\n\n**bold** and `code`\n\n"
            "[Risk register](../Risk-Register/Risk-Register.md)",
            source,
        )
        self.assertIn("<strong>bold</strong>", rendered)
        self.assertIn("<code>code</code>", rendered)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", rendered)
        self.assertNotIn("<script>", rendered)
        self.assertIn("/api/document?path=Brownfield/Risk-Register/Risk-Register.md", rendered)
        auto_field = dashboard.render_markdown(
            "| Item | Value |\n| --- | --- |\n"
            "| Organization | <!-- DISCOVERY-FIELD:START --> Example Directory "
            "<!-- DISCOVERY-FIELD:END --> |",
            source,
        )
        self.assertIn("Example Directory", auto_field)
        self.assertNotIn("DISCOVERY-FIELD", auto_field)
        current_state = dashboard.render_markdown(
            "# Identity\n\n## Current State\n\n"
            "Reviewer note.\n\n"
            "<!-- MAESTER-CURRENT-STATE:START -->\n"
            "- Plain-language automated observation.\n"
            "<!-- MAESTER-CURRENT-STATE:END -->\n",
            source,
        )
        self.assertIn("Plain-language automated observation.", current_state)
        self.assertIn("Reviewer note.", current_state)
        self.assertNotIn("MAESTER-CURRENT-STATE", current_state)
        discovery_review = dashboard.render_markdown(
            "<!-- DISCOVERY-REVIEW:START -->\n"
            "### Discovery Evidence Review\n\nCurrent observation.\n"
            "<!-- DISCOVERY-REVIEW:END -->",
            source,
        )
        self.assertIn("Current observation.", discovery_review)
        self.assertNotIn("DISCOVERY-REVIEW", discovery_review)
        priority_summary = dashboard.render_markdown(
            "<!-- REMEDIATION-PRIORITY-SUMMARY:START -->\n"
            "## Remediation Summary\n\n### By area\n\n| Area | Open | Closed |\n"
            "|---|---:|---:|\n| Identity | 1 | 0 |\n"
            "<!-- REMEDIATION-PRIORITY-SUMMARY:END -->",
            source,
        )
        self.assertIn("<h2>Remediation Summary</h2>", priority_summary)
        self.assertNotIn("REMEDIATION-PRIORITY-SUMMARY", priority_summary)
        server = dashboard.DashboardServer(("127.0.0.1", 0), None)
        server.RequestHandlerClass = dashboard.make_handler(
            self.tenant / "Remediation-Tracker.md",
            server.server_port,
        )
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            base_url = f"http://127.0.0.1:{server.server_port}"
            with urlopen(f"{base_url}/") as response:
                page = response.read().decode("utf-8")
                self.assertIn("Brownfield docs", page)
                self.assertIn("Greenfield docs", page)
                self.assertIn('"Azure"', page)
                self.assertNotIn("__AREA_CATEGORIES__", page)
                self.assertIn("Add risk", page)
                self.assertNotIn("__RISK_STATUSES__", page)

            with urlopen(f"{base_url}/api/docs?area=Brownfield") as response:
                documents = json.loads(response.read())
            self.assertTrue(any(doc["title"] == "Tenant Assessment Framework" for doc in documents))
            self.assertFalse(any("/Tenants/" in doc["path"] for doc in documents))

            with urlopen(
                f"{base_url}/api/document?path=Brownfield%2FAssessment-Framework%2FREADME.md"
            ) as response:
                document = json.loads(response.read())
            self.assertEqual(document["title"], "Tenant Assessment Framework")
            self.assertIn("<h1>Tenant Assessment Framework</h1>", document["html"])

            with self.assertRaises(HTTPError) as error:
                urlopen(f"{base_url}/api/document?path=Brownfield%2FTenants%2Fprivate.md")
            self.assertEqual(error.exception.code, 400)
        finally:
            server.shutdown()
            server.server_close()
            thread.join()

    def test_dashboard_selects_tenant_and_serves_its_assessment_documents(self):
        report = self.write_report(
            "TestResults-tenants.json",
            "2026-04-09T10:00:00+00:00",
            [("MT.0001", "Failed", "High", "First control")],
        )
        self.run_import(report)

        second_assessments = (
            self.root
            / "Brownfield"
            / "Tenants"
            / "tenant-two.example"
            / "Assessments"
        )
        second_assessments.mkdir(parents=True)
        for filename in (
            "Current-State-vs-Target-State.md",
            "Risk-Register.md",
            "Remediation-Tracker.md",
        ):
            shutil.copy(self.tenant / filename, second_assessments / filename)
        current_state = second_assessments / "Current-State-vs-Target-State.md"
        current_state.write_text(
            current_state.read_text(encoding="utf-8") + "\nTenant Two Marker\n",
            encoding="utf-8",
        )

        spec = importlib.util.spec_from_file_location(
            "remediation_dashboard_tenants",
            ROOT / "scripts" / "remediation-dashboard.py",
        )
        dashboard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(dashboard)
        server = dashboard.DashboardServer(("127.0.0.1", 0), None)
        server.RequestHandlerClass = dashboard.make_handler(
            self.tenant / "Remediation-Tracker.md",
            server.server_port,
        )
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            base_url = f"http://127.0.0.1:{server.server_port}"
            with urlopen(base_url) as response:
                page = response.read().decode("utf-8")
            self.assertIn(
                "riskField(form,'Risk status','status',item.status,'select',[\"Needs Assessment\"",
                page,
            )
            self.assertIn(
                '<option value="Needs Assessment">Needs Assessment</option>',
                page,
            )
            self.assertIn("Discovery assessment", page)
            self.assertIn('id="discoveryEditor"', page)
            self.assertIn('id="reloadDiscovery"', page)
            self.assertIn("cache:'no-store'", page)
            self.assertRegex(page, r"\.card\.discovery-preview\{[^}]*overflow:auto")
            with urlopen(f"{base_url}/api/tenants") as response:
                tenant_data = json.loads(response.read())
            self.assertEqual(tenant_data["selected"], "tenant.example")
            self.assertEqual(
                [tenant["key"] for tenant in tenant_data["tenants"]],
                ["tenant-two.example", "tenant.example"],
            )

            with urlopen(
                f"{base_url}/api/discovery-documents?tenantKey=tenant-two.example"
            ) as response:
                discovery_docs = json.loads(response.read())["documents"]
            self.assertEqual(len(discovery_docs), 9)
            self.assertEqual(discovery_docs[0]["name"], "01-Tenant-Inventory.md")
            with urlopen(
                f"{base_url}/api/discovery-document?tenantKey=tenant-two.example"
                "&name=01-Tenant-Inventory.md"
            ) as response:
                discovery_doc = json.loads(response.read())
            self.assertIn("# Tenant Inventory", discovery_doc["content"])

            edited_discovery = discovery_doc["content"] + (
                "\n## Assessor Notes\n\nValidated with the customer.\n"
            )
            discovery_request = Request(
                f"{base_url}/api/discovery-update",
                data=json.dumps({
                    "tenantKey": "tenant-two.example",
                    "name": "01-Tenant-Inventory.md",
                    "content": edited_discovery,
                }).encode(),
                headers={
                    "Content-Type": "application/json",
                    "Origin": f"http://127.0.0.1:{server.server_port}",
                },
                method="POST",
            )
            with urlopen(discovery_request) as response:
                updated_discovery = json.loads(response.read())
            self.assertIn("Validated with the customer.", updated_discovery["html"])
            self.assertIn(
                "Validated with the customer.",
                (second_assessments.parent / "Discovery" / "01-Tenant-Inventory.md")
                .read_text(encoding="utf-8"),
            )

            inventory_path = (
                second_assessments.parent / "Discovery" / "01-Tenant-Inventory.md"
            )
            latest_content = inventory_path.read_text(encoding="utf-8")
            latest_content += (
                "\n\n<!-- DISCOVERY-AUTO:START -->\n"
                "## Automated Discovery\n\n"
                "- **Captured:** latest-external-collection\n"
                "<!-- DISCOVERY-AUTO:END -->\n"
            )
            inventory_path.write_text(latest_content, encoding="utf-8")
            with urlopen(
                f"{base_url}/api/discovery-document?tenantKey=tenant-two.example"
                "&name=01-Tenant-Inventory.md"
            ) as response:
                refreshed_doc = json.loads(response.read())
            self.assertIn("latest-external-collection", refreshed_doc["content"])
            self.assertIn("latest-external-collection", refreshed_doc["html"])
            self.assertNotIn("DISCOVERY-AUTO:START", refreshed_doc["html"])

            large_discovery = edited_discovery + "\n\n" + ("x" * 40_000)
            large_discovery_request = Request(
                f"{base_url}/api/discovery-update",
                data=json.dumps({
                    "tenantKey": "tenant-two.example",
                    "name": "01-Tenant-Inventory.md",
                    "content": large_discovery,
                }).encode(),
                headers={
                    "Content-Type": "application/json",
                    "Origin": f"http://127.0.0.1:{server.server_port}",
                },
                method="POST",
            )
            with urlopen(large_discovery_request) as response:
                self.assertEqual(response.status, 200)

            invalid_discovery_request = Request(
                f"{base_url}/api/discovery-update",
                data=json.dumps({
                    "tenantKey": "tenant-two.example",
                    "name": "../README.md",
                    "content": "not allowed",
                }).encode(),
                headers={
                    "Content-Type": "application/json",
                    "Origin": f"http://127.0.0.1:{server.server_port}",
                },
                method="POST",
            )
            with self.assertRaises(HTTPError) as invalid_error:
                urlopen(invalid_discovery_request)
            self.assertEqual(invalid_error.exception.code, 400)

            try:
                with urlopen(
                    f"{base_url}/api/tenant-document?tenantKey=tenant-two.example&view=current"
                ) as response:
                    document = json.loads(response.read())
            except HTTPError as error:
                self.fail(f"Tenant document request failed: {error.read().decode()}")
            self.assertIn("Tenant Two Marker", document["html"])

            payload = json.dumps({
                "testId": "MT.0001",
                "tenantKey": "tenant-two.example",
                "owner": "Tenant Two Owner",
            }).encode()
            request = Request(
                f"{base_url}/api/update",
                data=payload,
                headers={
                    "Content-Type": "application/json",
                    "Origin": f"http://127.0.0.1:{server.server_port}",
                },
                method="POST",
            )
            with urlopen(request) as response:
                self.assertEqual(response.status, 200)
            self.assertIn(
                "| MT.0001 |",
                (second_assessments / "Remediation-Tracker.md").read_text(
                    encoding="utf-8"
                ),
            )
            self.assertIn(
                "Tenant Two Owner",
                (second_assessments / "Remediation-Tracker.md").read_text(
                    encoding="utf-8"
                ),
            )
            self.assertNotIn(
                "Tenant Two Owner",
                (self.tenant / "Remediation-Tracker.md").read_text(
                    encoding="utf-8"
                ),
            )

            with urlopen(
                f"{base_url}/api/risk-items?tenantKey=tenant-two.example"
            ) as response:
                risk_items = json.loads(response.read())
            risk = next(item for item in risk_items if item["testId"] == "MT.0001")
            self.assertEqual(risk["status"], "Needs Assessment")
            risk_payload = json.dumps({
                "riskId": risk["riskId"],
                "tenantKey": "tenant-two.example",
                "changes": {
                    "status": "Not a Risk",
                    "decisionNotes": "Reviewed and confirmed not applicable.",
                },
            }).encode()
            risk_request = Request(
                f"{base_url}/api/risk-update",
                data=risk_payload,
                headers={
                    "Content-Type": "application/json",
                    "Origin": f"http://127.0.0.1:{server.server_port}",
                },
                method="POST",
            )
            with urlopen(risk_request) as response:
                risk_items = json.loads(response.read())
            risk = next(item for item in risk_items if item["riskId"] == risk["riskId"])
            self.assertEqual(risk["status"], "Not a Risk")
            self.assertIn(
                "Reviewed and confirmed not applicable.",
                (second_assessments / "Risk-Register.md").read_text(
                    encoding="utf-8"
                ),
            )

            create_request = Request(
                f"{base_url}/api/risk-create",
                data=json.dumps({"tenantKey": "tenant-two.example"}).encode(),
                headers={
                    "Content-Type": "application/json",
                    "Origin": f"http://127.0.0.1:{server.server_port}",
                },
                method="POST",
            )
            with urlopen(create_request) as response:
                risk_items = json.loads(response.read())
            self.assertEqual(len(risk_items), 2)
            manual_risk = next(item for item in risk_items if item["testId"] == "")
            manual_payload = json.dumps({
                "tenantKey": "tenant-two.example",
                "riskId": manual_risk["riskId"],
                "changes": {
                    "riskStatement": "Because access controls are weak, unauthorized access may expose data.",
                    "affectedScope": "Microsoft 365 tenant",
                    "assessmentConfidence": "Confirmed",
                    "inherentImpact": "High",
                    "inherentLikelihood": "Likely",
                    "approvedPriority": "P1",
                    "owner": "Security",
                    "reviewDate": "2027-01-01",
                    "evidence": "Reviewed identity configuration.",
                    "evidenceDate": "2026-12-14",
                    "status": "Open",
                },
            }).encode()
            manual_update = Request(
                f"{base_url}/api/risk-update",
                data=manual_payload,
                headers={
                    "Content-Type": "application/json",
                    "Origin": f"http://127.0.0.1:{server.server_port}",
                },
                method="POST",
            )
            with urlopen(manual_update) as response:
                risk_items = json.loads(response.read())
            manual_risk = next(item for item in risk_items if item["riskId"] == manual_risk["riskId"])
            self.assertEqual(manual_risk["inherentRating"], "High")
            self.assertEqual(manual_risk["status"], "Open")

            consolidate_payload = json.dumps({
                "tenantKey": "tenant-two.example",
                "riskId": risk["riskId"],
                "changes": {
                    "status": "Not a Risk",
                    "decisionNotes": f"Consolidated under {manual_risk['riskId']}.",
                    "consolidatedUnder": manual_risk["riskId"],
                },
            }).encode()
            consolidate_request = Request(
                f"{base_url}/api/risk-update",
                data=consolidate_payload,
                headers={
                    "Content-Type": "application/json",
                    "Origin": f"http://127.0.0.1:{server.server_port}",
                },
                method="POST",
            )
            with urlopen(consolidate_request) as response:
                risk_items = json.loads(response.read())
            consolidated = next(item for item in risk_items if item["riskId"] == risk["riskId"])
            self.assertEqual(consolidated["consolidatedUnder"], manual_risk["riskId"])
        finally:
            server.shutdown()
            server.server_close()
            thread.join()

    def test_manual_risks_survive_later_maester_imports(self):
        first = self.write_report(
            "TestResults-manual-risk-first.json",
            "2026-04-10T10:00:00+00:00",
            [("MT.0001", "Failed", "High", "First control")],
        )
        self.run_import(first)

        spec = importlib.util.spec_from_file_location(
            "remediation_dashboard_manual_risk",
            ROOT / "scripts" / "remediation-dashboard.py",
        )
        dashboard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(dashboard)
        risk_path = self.tenant / "Risk-Register.md"
        risk_items = dashboard.create_risk_item(risk_path)
        manual_risk = next(item for item in risk_items if item["testId"] == "")
        dashboard.save_risk_item(
            risk_path,
            manual_risk["riskId"],
            {"riskStatement": "A manually identified operational risk."},
        )

        second = self.write_report(
            "TestResults-manual-risk-second.json",
            "2026-04-11T10:00:00+00:00",
            [
                ("MT.0001", "Failed", "High", "First control"),
                ("MT.0002", "Failed", "Medium", "Second control"),
            ],
        )
        self.run_import(second)

        rows = load_risk_register(risk_path)[2]
        self.assertIn(manual_risk["riskId"], rows)
        self.assertEqual(rows[manual_risk["riskId"]]["Maester Test ID"], "")
        self.assertEqual(
            rows[manual_risk["riskId"]]["Risk Statement"],
            "A manually identified operational risk.",
        )
        self.assertEqual(rows[manual_risk["riskId"]]["Risk Status"], "Needs Assessment")

    def test_updates_existing_tenant_records_and_tracks_transitions(self):
        first = self.write_report(
            "TestResults-first.json",
            "2026-01-01T10:00:00+00:00",
            [
                ("MT.0001", "Failed", "High", "First control"),
                ("MT.0002", "Error", "Critical", "Could not evaluate"),
                ("MT.0003", "Passed", "Low", "Third control"),
            ],
        )
        self.run_import(first)

        current = (self.tenant / "Current-State-vs-Target-State.md").read_text()
        risk = (self.tenant / "Risk-Register.md").read_text()
        remediation = (self.tenant / "Remediation-Tracker.md").read_text()
        self.assertIn("Latest Maester Assessment", current)
        self.assertIn("MT.0001", risk)
        self.assertNotIn("MT.0002 |", risk)
        self.assertIn("MT.0002", current)
        self.assertIn("Errors indicate Maester could not evaluate", current)
        self.assertIn("| P1 | 1 | 1 | 0 | 0 | 0 |", remediation)
        self.assertTrue(
            (self.tenant.parent / "Evidence" / "REM-MAE-MT-0001").is_dir()
        )

        risk_path = self.tenant / "Risk-Register.md"
        dashboard_spec = importlib.util.spec_from_file_location(
            "remediation_dashboard_risk",
            ROOT / "scripts" / "remediation-dashboard.py",
        )
        dashboard = importlib.util.module_from_spec(dashboard_spec)
        dashboard_spec.loader.exec_module(dashboard)
        dashboard.save_risk_item(
            risk_path,
            "R-MAE-MT-0001",
            {
                "category": "Security",
                "riskStatement": "Because authentication controls are weak, an attacker may access protected data.",
                "affectedScope": "Microsoft 365 tenant authentication",
                "assessmentConfidence": "Confirmed",
                "inherentImpact": "High",
                "inherentLikelihood": "Likely",
                "approvedPriority": "P1",
                "owner": "SecOps",
                "reviewDate": "2026-02-01",
                "evidence": "Archived Maester result and service-owner validation.",
                "evidenceDate": "2026-01-01",
                "status": "Open",
            },
        )
        remediation = remediation.replace(
            "| MT.0001 | F-MAE-MT-0001 | R-MAE-MT-0001 | First control | Identity | Automatic | P1 | Unassigned | Not Started |  | [Evidence folder](../Evidence/REM-MAE-MT-0001/) | Failed | [Maester test](https://example.test/MT.0001) |",
            "| MT.0001 | F-MAE-MT-0001 | R-MAE-MT-0001 | First control | Identity | Automatic | P1 | SecOps | Not Started | 2026-02-01 | Verified in portal | Failed | [Maester test](https://example.test/MT.0001) |",
        )
        (self.tenant / "Remediation-Tracker.md").write_text(remediation)

        second = self.write_report(
            "TestResults-second.json",
            "2026-01-02T10:00:00+00:00",
            [
                ("MT.0001", "Passed", "High", "First control"),
                ("MT.0002", "Error", "Critical", "Could not evaluate"),
                ("MT.0003", "Failed", "Low", "Third control"),
            ],
        )
        self.run_import(second)

        current = (self.tenant / "Current-State-vs-Target-State.md").read_text()
        risk = (self.tenant / "Risk-Register.md").read_text()
        remediation = (self.tenant / "Remediation-Tracker.md").read_text()
        self.assertIn("Pass observed; review closure", current)
        self.assertIn("Regression", current)
        self.assertIn("2026-01-01T10:00:00+00:00", current)
        risk_rows = load_risk_register(self.tenant / "Risk-Register.md")[2]
        self.assertEqual(risk_rows["R-MAE-MT-0001"]["Risk Status"], "Open")
        self.assertEqual(risk_rows["R-MAE-MT-0001"]["Latest Result"], "Passed")
        self.assertEqual(risk_rows["R-MAE-MT-0001"]["Inherent Score"], "9")
        self.assertEqual(risk_rows["R-MAE-MT-0001"]["Inherent Rating"], "High")
        self.assertEqual(risk_rows["R-MAE-MT-0001"]["Owner"], "SecOps")
        self.assertEqual(risk_rows["R-MAE-MT-0001"]["Approved Priority"], "P1")
        self.assertEqual(risk_rows["R-MAE-MT-0001"]["Category"], "Security")
        self.assertEqual(risk_rows["R-MAE-MT-0001"]["Category Source"], "Manual")
        self.assertIn(
            "| MT.0001 | F-MAE-MT-0001 | R-MAE-MT-0001 | First control | Identity | Automatic | P1 | SecOps | Validation Pending | 2026-02-01 | Verified in portal | Passed | [Maester test](https://example.test/MT.0001) |",
            remediation,
        )
        self.assertIn("MT.0003", remediation)
        self.assertIn("../../../Assessment-Framework/Risk-Scoring-Model.md", risk)
        self.assertIn("| P1 | 1 | 0 | 0 | 1 | 0 |", remediation)
        self.assertIn("| P3 | 1 | 1 | 0 | 0 | 0 |", remediation)
        dashboard.save_risk_item(
            self.tenant / "Risk-Register.md",
            "R-MAE-MT-0001",
            {"status": "Closed", "evidence": "Validation confirmed in the service portal."},
        )
        third = self.write_report(
            "TestResults-third.json",
            "2026-01-03T10:00:00+00:00",
            [
                ("MT.0001", "Failed", "High", "First control"),
                ("MT.0002", "Error", "Critical", "Could not evaluate"),
            ],
        )
        self.run_import(third)
        risk_rows = load_risk_register(self.tenant / "Risk-Register.md")[2]
        self.assertEqual(risk_rows["R-MAE-MT-0001"]["Risk Status"], "Reopened")
        self.assertEqual(risk_rows["R-MAE-MT-0001"]["First Seen"], "2026-01-01")
        self.assertEqual(risk_rows["R-MAE-MT-0001"]["Last Seen"], "2026-01-03")
        archived_runs = list((self.root / "Brownfield" / "Tenants" / "tenant.example" / "Results").iterdir())
        self.assertEqual(len(archived_runs), 3)


if __name__ == "__main__":
    unittest.main()
