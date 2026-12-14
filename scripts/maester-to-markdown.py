#!/usr/bin/env python3
"""Update a tenant's Brownfield working documents from Maester JSON."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BROWNFIELD = ROOT / "Brownfield"
TENANTS = BROWNFIELD / "Tenants"
START = "<!-- MAESTER-MANAGED:START -->"
END = "<!-- MAESTER-MANAGED:END -->"
RELEVANT_RESULTS = {"Failed", "Investigate"}
ERROR_RESULTS = {"Error"}
ALL_RESULTS = {"Passed", "Failed", "Investigate", "Error", "Skipped", "NotRun"}


def parse_args():
    parser = argparse.ArgumentParser(
        description="Update tenant-specific Brownfield documents from a Maester JSON report."
    )
    parser.add_argument("report", nargs="?", help="Path to a Maester TestResults JSON file")
    parser.add_argument(
        "--tenant-key",
        help="Override the report's primary domain for the tenant folder name",
    )
    return parser.parse_args()


def find_report(explicit: str | None) -> Path:
    if explicit:
        path = Path(explicit).expanduser().resolve()
        if not path.is_file():
            raise FileNotFoundError(f"Maester report not found: {path}")
        return path
    reports = [
        path
        for path in (ROOT / "test-results").rglob("TestResults-*.json")
        if not path.name.endswith("-affected-objects.json")
    ]
    if not reports:
        raise FileNotFoundError(
            "No TestResults-*.json found in test-results/. Pass a report path."
        )
    return max(reports, key=lambda path: path.stat().st_mtime)


def safe_tenant_key(value: str) -> str:
    key = re.sub(r"[^A-Za-z0-9.-]+", "-", value).strip(".-").lower()
    if not key or key in {".", ".."}:
        raise ValueError(f"Cannot use {value!r} as a tenant folder key")
    return key


def safe_text(value) -> str:
    if value is None:
        return ""
    return str(value).replace("|", "\\|").replace("\r", " ").replace("\n", " ").strip()


def priority_for(severity: str) -> str:
    return {
        "Critical": "P1",
        "High": "P1",
        "Medium": "P2",
        "Low": "P3",
        "Info": "P4",
    }.get(severity, "Review")


def load_report(path: Path) -> dict:
    with path.open(encoding="utf-8") as handle:
        report = json.load(handle)
    if not isinstance(report, dict) or not isinstance(report.get("Tests"), list):
        raise ValueError("Report must contain a top-level Tests array")
    tenant_context = report.get("TenantContext") or {}
    if not isinstance(tenant_context, dict):
        raise ValueError("Report TenantContext is invalid")
    duplicate_ids = set()
    test_ids = set()
    for test in report["Tests"]:
        test_id = test.get("Id")
        result = test.get("Result")
        if not test_id or result not in ALL_RESULTS:
            raise ValueError("A Maester test is missing an ID or has an unknown result")
        if test_id in test_ids:
            duplicate_ids.add(test_id)
        test_ids.add(test_id)
    if duplicate_ids:
        raise ValueError(f"Duplicate Maester test IDs: {', '.join(sorted(duplicate_ids))}")
    return report


def report_time(report: dict) -> datetime:
    value = report.get("ExecutedAt")
    if not value:
        raise ValueError("Maester report is missing ExecutedAt")
    normalized = value.replace("Z", "+00:00")
    normalized = re.sub(
        r"(?<=\.\d{6})\d+(?=(?:[+-]\d{2}:\d{2})?$)",
        "",
        normalized,
    )
    try:
        return datetime.fromisoformat(normalized)
    except ValueError as error:
        raise ValueError(f"Invalid Maester ExecutedAt value: {value}") from error


def read_previous_report(results_dir: Path) -> dict | None:
    if not results_dir.exists():
        return None
    runs = sorted(
        (path for path in results_dir.iterdir() if path.is_dir()),
        key=lambda path: path.name,
    )
    for run in reversed(runs):
        reports = [
            path
            for path in run.glob("TestResults-*.json")
            if not path.name.endswith("-affected-objects.json")
        ]
        if reports:
            with reports[0].open(encoding="utf-8") as handle:
                previous = json.load(handle)
            if isinstance(previous, dict) and isinstance(previous.get("Tests"), list):
                return previous
    return None


def parse_managed_table(path: Path) -> tuple[list[str], dict[str, dict[str, str]]]:
    if not path.exists():
        return [], {}
    text = path.read_text(encoding="utf-8")
    if START not in text or END not in text:
        return [], {}
    block = text.split(START, 1)[1].split(END, 1)[0]
    lines = [line.strip() for line in block.splitlines() if line.strip().startswith("|")]
    if len(lines) < 2:
        return [], {}
    headers = [value.strip() for value in lines[0].strip("|").split("|")]
    rows = {}
    for line in lines[2:]:
        values = [value.strip() for value in line.strip("|").split("|")]
        if len(values) != len(headers):
            continue
        row = dict(zip(headers, values))
        key = row.get("Maester Test ID")
        if key:
            rows[key] = row
    return headers, rows


def managed_block(lines: list[str]) -> str:
    return "\n".join([START, *lines, END])


def replace_managed_block(text: str, replacement: str, anchor: str | None = None) -> str:
    if START in text and END in text:
        before, tail = text.split(START, 1)
        _, after = tail.split(END, 1)
        return before + replacement + after
    if anchor and anchor in text:
        return text.replace(anchor, f"{replacement}\n\n{anchor}", 1)
    return text.rstrip() + "\n\n" + replacement + "\n"


def table_lines(headers: list[str], rows: list[list[str]]) -> list[str]:
    result = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    result.extend("| " + " | ".join(row) + " |" for row in rows)
    return result


def update_remediation_summary(content: str, rows: list[list[str]]) -> str:
    headers = [
        "Priority", "Total", "Open", "In Progress", "Validation Pending", "Complete"
    ]
    priorities = ("P1", "P2", "P3", "P4")
    counts = {
        priority: {
            "Total": 0,
            "Open": 0,
            "In Progress": 0,
            "Validation Pending": 0,
            "Complete": 0,
        }
        for priority in priorities
    }
    for row in rows:
        priority = row[4]
        status = row[6]
        if priority not in counts:
            continue
        counts[priority]["Total"] += 1
        if status in {"In Progress"}:
            counts[priority]["In Progress"] += 1
        elif status == "Validation Pending":
            counts[priority]["Validation Pending"] += 1
        elif status in {"Complete", "Closed"}:
            counts[priority]["Complete"] += 1
        else:
            counts[priority]["Open"] += 1

    summary_rows = [
        [priority, *(str(counts[priority][header]) for header in headers[1:])]
        for priority in priorities
    ]
    generated = table_lines(headers, summary_rows)
    lines = content.splitlines()
    summary_heading = next(
        (index for index, line in enumerate(lines) if line.strip() == "## Summary"),
        None,
    )
    if summary_heading is None:
        return content
    table_start = next(
        (index for index in range(summary_heading + 1, len(lines)) if lines[index].startswith("|")),
        None,
    )
    if table_start is None:
        return content
    table_end = table_start
    while table_end < len(lines) and lines[table_end].startswith("|"):
        table_end += 1
    updated = lines[:table_start] + generated + lines[table_end:]
    return "\n".join(updated) + "\n"


def test_map(report: dict) -> dict[str, dict]:
    return {test["Id"]: test for test in report["Tests"]}


def transition(previous: str | None, current: str) -> str:
    if current in {"Failed", "Investigate"}:
        if previous in {"Passed"}:
            return "Regression"
        if previous in {"Failed", "Investigate"}:
            return "Still failing"
        return "New finding"
    if current == "Passed":
        if previous in {"Failed", "Investigate"}:
            return "Pass observed; review closure"
        return "Passed"
    if current == "Error":
        return "Unable to assess"
    return "Not assessed"


def current_state_content(
    report: dict,
    report_path: Path,
    run_path: Path,
    previous_report: dict | None,
    same_report_reimport: bool,
    target: Path,
) -> None:
    template = (
        target.read_text(encoding="utf-8")
        if target.exists()
        else (BROWNFIELD / "Current-State-vs-Target-State.md").read_text(
            encoding="utf-8"
        )
    )
    executed = report_time(report)
    tenant = report.get("TenantName") or "Tenant"
    context = report.get("TenantContext") or {}
    domain = context.get("PrimaryDomain") or "Not present in report"
    replacements = {
        "| Organization | |": f"| Organization | {safe_text(tenant)} (`{safe_text(domain)}`) |",
        "| Assessment Date | |": f"| Assessment Date | {executed.date().isoformat()} |",
        "| Assessor | |": "| Assessor | Maester (automated evidence; reviewer pending) |",
        "| Tenant Health Score | |": "| Tenant Health Score | Not calculated by Maester |",
    }
    for old, new in replacements.items():
        template = template.replace(old, new, 1)

    previous_tests = test_map(previous_report) if previous_report else {}
    findings = []
    resolved = []
    for test in report["Tests"]:
        status = test["Result"]
        previous = previous_tests.get(test["Id"], {}).get("Result")
        test_id = safe_text(test["Id"])
        help_url = test.get("HelpUrl")
        test_label = f"[{test_id}]({help_url})" if help_url else test_id
        if status in RELEVANT_RESULTS:
            findings.append([
                test_label,
                safe_text(test.get("Title") or test.get("Name") or ""),
                safe_text(test.get("Block") or test.get("Product") or ""),
                safe_text(test.get("Severity") or "Info"),
                status,
                priority_for(test.get("Severity") or "Info"),
                transition(previous, status),
                "Unreviewed",
            ])
        elif status == "Passed" and previous in RELEVANT_RESULTS:
            resolved.append([
                test_label,
                safe_text(test.get("Title") or test.get("Name") or ""),
                previous,
                "Pass observed; review closure",
            ])

    errors = [
        [safe_text(test["Id"]), safe_text(test.get("Title", ""))]
        for test in report["Tests"]
        if test["Result"] in ERROR_RESULTS
    ]
    result_counts = {
        result: sum(1 for test in report["Tests"] if test["Result"] == result)
        for result in ("Passed", "Failed", "Investigate", "Error", "Skipped", "NotRun")
    }
    template = template.replace(
        "Summary of current tenant condition.",
        (
            f"Maester evaluated {len(report['Tests'])} tests: {result_counts['Passed']} passed, "
            f"{result_counts['Failed']} failed, {result_counts['Investigate']} require investigation, "
            f"{result_counts['Error']} errored, {result_counts['Skipped']} were skipped, and "
            f"{result_counts['NotRun']} were not run. Failed and investigate results require "
            "evidence review before they are treated as confirmed gaps."
        ),
        1,
    )
    template = template.replace(
        "Summary of desired state based on organizational standards and reference architecture.",
        (
            "Compare tenant configuration with the organization's approved standards and "
            "target architecture. Maester baselines are evidence sources, not a substitute "
            "for an approved tenant-specific target state."
        ),
        1,
    )
    lines = [
        "## Latest Maester Assessment",
        "",
        f"- **Run:** {executed.isoformat(timespec='seconds')}",
        f"- **Maester version:** {safe_text((report.get('CurrentVersion') or {}).get('Major'))}.{safe_text((report.get('CurrentVersion') or {}).get('Minor'))}.{safe_text((report.get('CurrentVersion') or {}).get('Build'))}",
        f"- **Source report:** [archived result](../Results/{run_path.name}/{report_path.name})",
        f"- **Previous run:** {'this exact report was already imported; no new run comparison' if same_report_reimport else 'available for comparison' if previous_report else 'none; this is the baseline'}",
        "- **Note:** Maester severity is not a business risk rating. Suggested priority requires review.",
        "",
        "| Result | Count |",
        "|---|---:|",
        *[f"| {key} | {value} |" for key, value in result_counts.items()],
        "",
        "### Current findings (failed or investigate)",
        "",
        *table_lines(
            ["Maester Test ID", "Finding", "Area", "Severity", "Result", "Suggested Priority", "Change", "Review"],
            findings,
        ),
        "",
        "### Previously failing tests now passing (closure review)",
        "",
        "A pass does not automatically close a risk or remediation item; verify the control and update its owner-approved status.",
        "",
        *table_lines(
            ["Maester Test ID", "Finding", "Previous Result", "Change"],
            resolved,
        ),
        "",
        "### Test errors (not treated as findings)",
        "",
        "Errors indicate Maester could not evaluate a test. They must not be interpreted as a pass or configuration failure.",
        "",
        *table_lines(["Maester Test ID", "Test"], errors),
        "",
        "### Run history",
        "",
        "| Run | Passed | Failed | Investigate | Error | Skipped | Not run |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for archived_report in sorted((target.parent.parent / "Results").glob("*/*.json")):
        if archived_report.name.endswith("-affected-objects.json"):
            continue
        try:
            with archived_report.open(encoding="utf-8") as handle:
                archived = json.load(handle)
            archived_time = report_time(archived)
        except (OSError, ValueError, json.JSONDecodeError):
            continue
        counts = {
            result: sum(1 for test in archived["Tests"] if test.get("Result") == result)
            for result in ("Passed", "Failed", "Investigate", "Error", "Skipped", "NotRun")
        }
        lines.append(
            f"| {archived_time.isoformat(timespec='seconds')} | {counts['Passed']} | "
            f"{counts['Failed']} | {counts['Investigate']} | {counts['Error']} | "
            f"{counts['Skipped']} | {counts['NotRun']} |"
        )
    block = managed_block(lines)
    updated = replace_managed_block(template, block, "# Gap Matrix")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(updated.rstrip() + "\n", encoding="utf-8")


def update_risk_register(
    report: dict,
    report_path: Path,
    run_path: Path,
    previous_report: dict | None,
    target: Path,
) -> None:
    template_path = BROWNFIELD / "Risk-Register" / "Risk-Register.md"
    existing_headers, existing = parse_managed_table(target)
    previous_tests = test_map(previous_report) if previous_report else {}
    current_tests = test_map(report)
    tracked_ids = {
        test["Id"]
        for test in (previous_report or {}).get("Tests", [])
        if test.get("Result") in RELEVANT_RESULTS
    }
    tracked_ids.update(
        test["Id"] for test in report["Tests"] if test["Result"] in RELEVANT_RESULTS
    )
    headers = [
        "Maester Test ID", "Risk ID", "Finding", "Maester Severity",
        "Latest Result", "Suggested Priority", "Impact", "Likelihood",
        "Score", "Owner", "Risk Status", "First Seen", "Last Seen",
    ]
    rows = []
    detail_rows = []
    for test_id in sorted(tracked_ids):
        current = current_tests.get(test_id)
        previous = previous_tests.get(test_id)
        source = current or previous
        if not source:
            continue
        old = existing.get(test_id, {})
        current_status = current.get("Result") if current else "Not in latest run"
        previous_status = previous.get("Result") if previous else None
        if current_status == "Passed" and previous_status in RELEVANT_RESULTS:
            risk_status = old.get("Risk Status", "Open")
            if risk_status in {"Open", "Reopened"}:
                risk_status = "Pass observed; review closure"
        elif current_status in RELEVANT_RESULTS:
            risk_status = "Reopened" if previous_status == "Passed" else "Open"
        else:
            risk_status = old.get("Risk Status", "Open")
        severity = source.get("Severity") or "Info"
        suggested = old.get("Suggested Priority") or priority_for(severity)
        risk_id = old.get("Risk ID") or f"R-MAE-{re.sub(r'[^A-Za-z0-9]+', '-', test_id).strip('-')}"
        title = safe_text(source.get("Title") or source.get("Name") or "")
        first_seen = old.get("First Seen") or (report_time(report).date().isoformat() if current_status in RELEVANT_RESULTS else "")
        last_seen = report_time(report).date().isoformat() if current and current_status in RELEVANT_RESULTS else old.get("Last Seen", "")
        rows.append([
            safe_text(test_id), safe_text(risk_id), title, safe_text(severity),
            safe_text(current_status), safe_text(suggested),
            old.get("Impact", "To assess"),
            old.get("Likelihood", "To assess"),
            old.get("Score", "-"), old.get("Owner", "Unassigned"),
            safe_text(risk_status), safe_text(first_seen), safe_text(last_seen),
        ])
        help_url = source.get("HelpUrl") or ""
        reference = f"[Maester test]({help_url})" if help_url else "Maester test"
        detail_rows.extend([
            f"### {safe_text(risk_id)} — {title}",
            "",
            f"- **Maester test:** `{safe_text(test_id)}`",
            f"- **Reference:** {reference}",
            f"- **Observed status:** {safe_text(current_status)}",
            f"- **Maester severity:** {safe_text(severity)}",
            f"- **Impact / likelihood:** To assess with the service owner",
            f"- **Owner:** {old.get('Owner', 'Unassigned')}",
            f"- **Remediation:** See `{safe_text(test_id)}` in the tenant remediation tracker.",
            "",
        ])

    lines = [
        "# Active Risks",
        "",
        "Maester status is evidence, not an approved risk decision. Assess impact, likelihood, and compensating controls with the service owner.",
        "",
        *table_lines(headers, rows),
        "",
        "# Detailed Risk Entries",
        "",
        *detail_rows,
        f"**Latest source:** [Maester result](../Results/{run_path.name}/{report_path.name})",
    ]
    if target.exists():
        content = replace_managed_block(
            target.read_text(encoding="utf-8"), managed_block(lines)
        )
    else:
        intro = template_path.read_text(encoding="utf-8").split("# Active Risks", 1)[0].rstrip()
        intro = intro.replace(
            "(../Assessment-Framework/", "(../../../Assessment-Framework/"
        ).replace(
            "(../Remediation-Roadmap/", "(../../../Remediation-Roadmap/"
        )
        content = intro + "\n\n" + managed_block(lines) + "\n"
    content = re.sub(
        r"\((?:\.\./)(?!\.\./)Assessment-Framework/",
        "(../../../Assessment-Framework/",
        content,
    )
    content = re.sub(
        r"\((?:\.\./)(?!\.\./)Remediation-Roadmap/",
        "(../../../Remediation-Roadmap/",
        content,
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def update_remediation_tracker(
    report: dict,
    previous_report: dict | None,
    target: Path,
) -> None:
    template_path = BROWNFIELD / "Remediation-Roadmap" / "Remediation-Tracker.md"
    _, existing = parse_managed_table(target)
    previous_tests = test_map(previous_report) if previous_report else {}
    current_tests = test_map(report)
    tracked_ids = {
        test["Id"]
        for test in (previous_report or {}).get("Tests", [])
        if test.get("Result") in RELEVANT_RESULTS
    }
    tracked_ids.update(
        test["Id"] for test in report["Tests"] if test["Result"] in RELEVANT_RESULTS
    )
    headers = [
        "Maester Test ID", "Finding ID", "Risk ID", "Finding",
        "Suggested Priority", "Owner", "Status", "Target Date",
        "Validation Evidence", "Latest Maester Result", "Reference",
    ]
    rows = []
    detail_rows = []
    evidence_root = target.parent.parent / "Evidence"
    for test_id in sorted(tracked_ids):
        current = current_tests.get(test_id)
        previous = previous_tests.get(test_id)
        source = current or previous
        if not source:
            continue
        old = existing.get(test_id, {})
        old_status = old.get("Status", "Not Started")
        latest = current.get("Result") if current else "Not in latest run"
        if latest == "Passed" and previous and previous.get("Result") in RELEVANT_RESULTS:
            status = "Validation Pending" if old_status not in {"Complete", "Closed"} else old_status
        elif latest in RELEVANT_RESULTS:
            status = "Reopened" if old_status in {"Complete", "Closed"} or (previous and previous.get("Result") == "Passed") else old_status
        else:
            status = old_status
        severity = source.get("Severity") or "Info"
        slug = re.sub(r"[^A-Za-z0-9]+", "-", test_id).strip("-")
        finding_id = old.get("Finding ID") or f"F-MAE-{slug}"
        risk_id = old.get("Risk ID") or f"R-MAE-{slug}"
        remediation_id = f"REM-MAE-{slug}"
        evidence_folder = evidence_root / remediation_id
        evidence_folder.mkdir(parents=True, exist_ok=True)
        evidence_link = f"[Evidence folder](../Evidence/{remediation_id}/)"
        validation_evidence = old.get("Validation Evidence", "")
        if not validation_evidence or validation_evidence == "Pending":
            validation_evidence = evidence_link
        rows.append([
            safe_text(test_id), safe_text(finding_id), safe_text(risk_id),
            safe_text(source.get("Title") or source.get("Name") or ""),
            old.get("Suggested Priority") or priority_for(severity),
            old.get("Owner", "Unassigned"), safe_text(status),
            old.get("Target Date", ""), validation_evidence,
            safe_text(latest),
            f"[Maester test]({source.get('HelpUrl')})" if source.get("HelpUrl") else "",
        ])
        detail_rows.extend([
            f"### {safe_text(finding_id)} — {safe_text(source.get('Title') or source.get('Name') or '')}",
            "",
            f"- **Maester test:** `{safe_text(test_id)}`",
            f"- **Reference:** {source.get('HelpUrl') or 'See archived Maester report'}",
            f"- **Evidence folder:** `Brownfield/Tenants/{target.parent.parent.name}/Evidence/{remediation_id}/`",
            f"- **Implementation steps:** Review the linked Maester test and validate the recommended control in the tenant before changing configuration.",
            "- **Prerequisites:** Confirm licensing, business requirements, dependencies, and change approval.",
            "- **Pilot:** Validate with a representative, limited scope before broad deployment.",
            "- **Rollback:** Document a control-specific rollback before implementation.",
            "- **Validation:** Rerun the same Maester test and verify the setting in the administrative portal.",
            "",
        ])

    content_lines = [
        "# Active Remediation Items",
        "",
        "The suggested priority maps Maester severity only; review business impact before scheduling work.",
        "",
        *table_lines(headers, rows),
        "",
        "## Implementation Details",
        "",
        *detail_rows,
    ]
    if target.exists():
        content = replace_managed_block(
            target.read_text(encoding="utf-8"), managed_block(content_lines)
        )
    else:
        template = template_path.read_text(encoding="utf-8")
        intro = template.split("# Active Remediation Items", 1)[0].rstrip()
        priority_definitions = (
            "# Priority Definitions" + template.split("# Priority Definitions", 1)[1]
            if "# Priority Definitions" in template
            else ""
        )
        content = (
            intro + "\n\n" + managed_block(content_lines) + "\n\n" + priority_definitions
        )
    content = update_remediation_summary(content, rows)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def archive_report(report_path: Path, report: dict, results_dir: Path) -> Path:
    report_bytes = report_path.read_bytes()
    if results_dir.exists():
        for archived in results_dir.glob(f"*/{report_path.name}"):
            if archived.is_file() and archived.read_bytes() == report_bytes:
                return archived.parent

    executed = report_time(report)
    run_name = executed.strftime("%Y-%m-%d_%H%M%S")
    run_path = results_dir / run_name
    suffix = 1
    while run_path.exists():
        run_path = results_dir / f"{run_name}_{suffix}"
        suffix += 1
    run_path.mkdir(parents=True)

    stem = report_path.name.removesuffix(".json")
    related = sorted(report_path.parent.glob(f"{stem}*"))
    if report_path not in related:
        related.append(report_path)
    for path in related:
        if path.is_file():
            shutil.copy2(path, run_path / path.name)
    return run_path


def main() -> int:
    args = parse_args()
    try:
        report_path = find_report(args.report)
        report = load_report(report_path)
        context = report.get("TenantContext") or {}
        tenant_value = args.tenant_key or context.get("PrimaryDomain")
        if not tenant_value:
            raise ValueError(
                "Report has no primary domain. Supply --tenant-key with a stable tenant alias."
            )
        tenant_key = safe_tenant_key(tenant_value)
        tenant_root = TENANTS / tenant_key
        assessments = tenant_root / "Assessments"
        results_dir = tenant_root / "Results"
        previous_report = read_previous_report(results_dir)
        same_report_reimport = previous_report == report
        if (
            previous_report
            and report_time(previous_report) > report_time(report)
            and previous_report != report
        ):
            raise ValueError(
                "This report predates the latest archived tenant assessment; "
                "refusing to overwrite the current tenant records with stale results."
            )
        run_path = archive_report(report_path, report, results_dir)

        current_state_content(
            report,
            report_path,
            run_path,
            previous_report,
            same_report_reimport,
            assessments / "Current-State-vs-Target-State.md",
        )
        update_risk_register(
            report,
            report_path,
            run_path,
            previous_report,
            assessments / "Risk-Register.md",
        )
        update_remediation_tracker(
            report,
            previous_report,
            assessments / "Remediation-Tracker.md",
        )
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"Maester import failed: {error}", file=sys.stderr)
        return 1

    print(f"Updated tenant assessment: {tenant_root}")
    print(f"Archived Maester evidence: {run_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
