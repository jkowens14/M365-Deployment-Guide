import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]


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
        for source, relative in (
            ("Brownfield/Current-State-vs-Target-State.md", "Brownfield/Current-State-vs-Target-State.md"),
            ("Brownfield/Risk-Register/Risk-Register.md", "Brownfield/Risk-Register/Risk-Register.md"),
            ("Brownfield/Remediation-Roadmap/Remediation-Tracker.md", "Brownfield/Remediation-Roadmap/Remediation-Tracker.md"),
        ):
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / source, target)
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

    def run_import(self, report=None):
        command = [sys.executable, str(self.root / "scripts" / "maester-to-markdown.py")]
        if report:
            command.append(str(report))
        result = subprocess.run(
            command,
            cwd=self.root,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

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
                "priority": "P1",
                "owner": "Operations",
                "status": "In Progress",
                "targetDate": "2026-05-01",
                "evidence": "[Evidence](../Evidence/REM-MAE-MT-0001/test.png)",
            },
        )

        content = tracker.read_text(encoding="utf-8")
        self.assertEqual(items[0]["owner"], "Operations")
        self.assertEqual(items[0]["status"], "In Progress")
        self.assertEqual(items[0]["priority"], "P1")
        self.assertEqual(items[0]["targetDate"], "2026-05-01")
        self.assertIn("| P1 | 1 | 0 | 1 | 0 | 0 |", content)
        self.assertIn("[Evidence](../Evidence/REM-MAE-MT-0001/test.png)", content)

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

        risk = risk.replace(
            "| MT.0001 | R-MAE-MT-0001 | First control | High | Failed | P1 | To assess | To assess | - | Unassigned | Open |",
            "| MT.0001 | R-MAE-MT-0001 | First control | High | Failed | P1 | High | Likely | 12 | SecOps | Open |",
        )
        remediation = remediation.replace(
            "| MT.0001 | F-MAE-MT-0001 | R-MAE-MT-0001 | First control | P1 | Unassigned | Not Started |  | [Evidence folder](../Evidence/REM-MAE-MT-0001/) | Failed | [Maester test](https://example.test/MT.0001) |",
            "| MT.0001 | F-MAE-MT-0001 | R-MAE-MT-0001 | First control | P1 | SecOps | Not Started | 2026-02-01 | Verified in portal | Failed | [Maester test](https://example.test/MT.0001) |",
        )
        (self.tenant / "Risk-Register.md").write_text(risk)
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
        self.assertIn("| MT.0001 | R-MAE-MT-0001 | First control | High | Passed | P1 | High | Likely | 12 | SecOps | Pass observed; review closure |", risk)
        self.assertIn(
            "| MT.0001 | F-MAE-MT-0001 | R-MAE-MT-0001 | First control | P1 | SecOps | Validation Pending | 2026-02-01 | Verified in portal | Passed | [Maester test](https://example.test/MT.0001) |",
            remediation,
        )
        self.assertIn("MT.0003", remediation)
        self.assertIn("../../../Assessment-Framework/Risk-Scoring-Model.md", risk)
        self.assertIn("| P1 | 1 | 0 | 0 | 1 | 0 |", remediation)
        self.assertIn("| P3 | 1 | 1 | 0 | 0 | 0 |", remediation)
        archived_runs = list((self.root / "Brownfield" / "Tenants" / "tenant.example" / "Results").iterdir())
        self.assertEqual(len(archived_runs), 2)


if __name__ == "__main__":
    unittest.main()
