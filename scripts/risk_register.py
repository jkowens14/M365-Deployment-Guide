"""Shared risk-register schema, scoring, and Markdown persistence helpers."""

from __future__ import annotations

from datetime import date
from pathlib import Path
import re
import uuid

from priority_summary import AREA_CATEGORIES

START = "<!-- MAESTER-MANAGED:START -->"
END = "<!-- MAESTER-MANAGED:END -->"

IMPACTS = ("Low", "Medium", "High", "Critical")
LIKELIHOODS = ("Rare", "Possible", "Likely", "Almost Certain")
CONFIDENCE_LEVELS = ("Confirmed", "Likely", "Unable to Validate")
PRIORITIES = ("P1", "P2", "P3", "P4")
RISK_STATUSES = (
    "Needs Assessment",
    "Open",
    "Treatment Planned",
    "Accepted",
    "Mitigated - Verify",
    "Reopened",
    "Closed",
    "Not a Risk",
)
TREATMENT_RESPONSES = ("Avoid", "Mitigate", "Transfer", "Accept")

RISK_HEADERS = (
    "Maester Test ID",
    "Risk ID",
    "Finding",
    "Category",
    "Category Source",
    "Risk Statement",
    "Affected Scope",
    "Assessment Confidence",
    "Latest Result",
    "Maester Severity",
    "Suggested Priority",
    "Approved Priority",
    "Inherent Impact",
    "Inherent Likelihood",
    "Inherent Score",
    "Inherent Rating",
    "Existing Controls",
    "Residual Impact",
    "Residual Likelihood",
    "Residual Score",
    "Residual Rating",
    "Treatment Response",
    "Treatment Plan",
    "Owner",
    "Target Date",
    "Risk Status",
    "Review Date",
    "Accepted By",
    "Acceptance Date",
    "Acceptance Rationale",
    "Decision Notes",
    "Consolidated Under",
    "Evidence",
    "Evidence Date",
    "Remediation ID",
    "First Seen",
    "Last Seen",
    "Reference",
)

EDITABLE_FIELDS = {
    "category": "Category",
    "riskStatement": "Risk Statement",
    "affectedScope": "Affected Scope",
    "assessmentConfidence": "Assessment Confidence",
    "inherentImpact": "Inherent Impact",
    "inherentLikelihood": "Inherent Likelihood",
    "existingControls": "Existing Controls",
    "residualImpact": "Residual Impact",
    "residualLikelihood": "Residual Likelihood",
    "treatmentResponse": "Treatment Response",
    "treatmentPlan": "Treatment Plan",
    "owner": "Owner",
    "targetDate": "Target Date",
    "approvedPriority": "Approved Priority",
    "status": "Risk Status",
    "reviewDate": "Review Date",
    "acceptedBy": "Accepted By",
    "acceptanceDate": "Acceptance Date",
    "acceptanceRationale": "Acceptance Rationale",
    "decisionNotes": "Decision Notes",
    "consolidatedUnder": "Consolidated Under",
    "evidence": "Evidence",
    "evidenceDate": "Evidence Date",
    "remediationId": "Remediation ID",
}

MAX_LENGTHS = {
    "riskStatement": 2000,
    "affectedScope": 1000,
    "existingControls": 2000,
    "treatmentPlan": 2000,
    "acceptanceRationale": 2000,
    "decisionNotes": 2000,
    "evidence": 2000,
}

_IMPACT_VALUES = dict(zip(IMPACTS, range(1, 5)))
_LIKELIHOOD_VALUES = dict(zip(LIKELIHOODS, range(1, 5)))
_RATING_BANDS = (
    (12, "Critical"),
    (8, "High"),
    (4, "Moderate"),
    (1, "Low"),
)
_REVIEW_STATUSES = {
    "Open",
    "Treatment Planned",
    "Accepted",
    "Mitigated - Verify",
    "Reopened",
    "Closed",
}
_DATE_FIELDS = ("Target Date", "Review Date", "Acceptance Date", "Evidence Date")


def calculate_risk(impact: str, likelihood: str) -> tuple[str, str]:
    impact_value = _IMPACT_VALUES.get(impact)
    likelihood_value = _LIKELIHOOD_VALUES.get(likelihood)
    if impact_value is None or likelihood_value is None:
        return "", ""
    score = impact_value * likelihood_value
    rating = next(name for threshold, name in _RATING_BANDS if score >= threshold)
    return str(score), rating


def _legacy_status(row: dict[str, str]) -> str:
    status = row.get("Risk Status", "")
    if status == "Open":
        if "Impact" in row or "Likelihood" in row:
            impact = row.get("Impact", "To assess")
            likelihood = row.get("Likelihood", "To assess")
            return "Open" if impact in IMPACTS and likelihood in LIKELIHOODS else "Needs Assessment"
    if status == "Pass observed; review closure":
        return "Mitigated - Verify"
    if status in RISK_STATUSES:
        return status
    if status == "Reopened":
        return "Reopened"
    return "Needs Assessment"


def normalize_risk_row(row: dict[str, str]) -> dict[str, str]:
    item = {header: row.get(header, "") for header in RISK_HEADERS}
    item["Category"] = item["Category"] or "Unassigned / Other"
    item["Category Source"] = item["Category Source"] or (
        "Manual" if not item["Maester Test ID"] else "Automatic"
    )
    item["Risk Status"] = _legacy_status(row)
    item["Inherent Impact"] = (
        item["Inherent Impact"]
        or (row.get("Impact", "") if row.get("Impact") in IMPACTS else "")
    )
    item["Inherent Likelihood"] = (
        item["Inherent Likelihood"]
        or (row.get("Likelihood", "") if row.get("Likelihood") in LIKELIHOODS else "")
    )
    item["Existing Controls"] = (
        item["Existing Controls"] or row.get("Compensating Controls", "")
    )
    item["Treatment Plan"] = item["Treatment Plan"] or row.get("Mitigation", "")
    item["Approved Priority"] = item["Approved Priority"] or row.get(
        "Approved Remediation Priority", ""
    )
    item["Acceptance Rationale"] = (
        item["Acceptance Rationale"] or row.get("Risk Acceptance Rationale", "")
    )
    item["Inherent Score"], item["Inherent Rating"] = calculate_risk(
        item["Inherent Impact"], item["Inherent Likelihood"]
    )
    item["Residual Score"], item["Residual Rating"] = calculate_risk(
        item["Residual Impact"], item["Residual Likelihood"]
    )
    return item


def _split_markdown_row(line: str) -> list[str]:
    value = line.strip()
    if value.startswith("|"):
        value = value[1:]
    if value.endswith("|"):
        value = value[:-1]
    cells = []
    current = []
    escaped = False
    for character in value:
        if character == "|" and not escaped:
            cells.append("".join(current).strip())
            current = []
        else:
            current.append(character)
        if character == "\\" and not escaped:
            escaped = True
        else:
            escaped = False
    cells.append("".join(current).strip())
    return cells


def find_risk_tables(lines: list[str]):
    try:
        start = next(index for index, line in enumerate(lines) if line.strip() == START)
        end = next(
            index
            for index in range(start + 1, len(lines))
            if lines[index].strip() == END
        )
    except StopIteration:
        return []

    tables = []
    index = start + 1
    while index < end - 1:
        if not lines[index].startswith("|"):
            index += 1
            continue
        headers = _split_markdown_row(lines[index])
        if "Maester Test ID" not in headers or "Risk ID" not in headers:
            index += 1
            continue
        header_index = index
        row_indices = []
        rows = []
        index += 2
        while index < end and lines[index].startswith("|"):
            cells = _split_markdown_row(lines[index])
            if len(cells) != len(headers):
                raise ValueError("Risk register contains a malformed table row")
            row = dict(zip(headers, cells))
            risk_id = row.get("Risk ID", "").strip()
            if risk_id:
                row_indices.append(index)
                rows.append(row)
            index += 1
        tables.append((header_index, headers, row_indices, rows))
    return tables


def load_risk_register(path: Path):
    if not path.exists():
        return "", [], {}, ""
    content = path.read_text(encoding="utf-8")
    lines = content.splitlines()
    rows = {}
    for _, _, _, table_rows in find_risk_tables(lines):
        for row in table_rows:
            item = normalize_risk_row(row)
            risk_id = item["Risk ID"]
            if risk_id in rows:
                raise ValueError(f"Duplicate risk ID in risk register: {risk_id}")
            rows[risk_id] = item
    source = next(
        (
            line
            for line in lines
            if line.startswith("**Latest source:**")
        ),
        "",
    )
    return content, lines, rows, source


def save_risk_register(
    path: Path,
    rows: list[dict[str, str]],
    latest_source: str = "",
) -> None:
    content = path.read_text(encoding="utf-8") if path.exists() else ""
    rows = [normalize_risk_row(row) for row in rows]
    risk_ids = [row["Risk ID"] for row in rows]
    if len(risk_ids) != len(set(risk_ids)):
        raise ValueError("Risk register contains duplicate risk IDs")
    block = "\n".join(
        [START, *render_risk_register_block(rows, latest_source), END]
    )
    if START in content and END in content:
        before, tail = content.split(START, 1)
        _, after = tail.split(END, 1)
        content = before + block + after
    else:
        content = content.rstrip() + "\n\n" + block + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".md.tmp")
    temporary.write_text(content, encoding="utf-8")
    temporary.replace(path)


def create_risk_row(category: str = "Unassigned / Other") -> dict[str, str]:
    if category not in AREA_CATEGORIES:
        raise ValueError("Choose a supported risk category")
    return normalize_risk_row({
        "Risk ID": f"R-MAN-{uuid.uuid4().hex[:8].upper()}",
        "Finding": "Manually identified risk",
        "Category": category,
        "Category Source": "Manual",
        "Latest Result": "Manual",
        "Risk Status": "Needs Assessment",
    })


def validate_risk_item(item: dict[str, str]) -> None:
    if item["Category"] not in AREA_CATEGORIES:
        raise ValueError("Choose a supported risk category")
    if item["Category Source"] not in {"Automatic", "Manual"}:
        raise ValueError("Risk category source must be Automatic or Manual")
    if item["Assessment Confidence"] and item["Assessment Confidence"] not in CONFIDENCE_LEVELS:
        raise ValueError("Choose a supported assessment confidence")
    if item["Risk Status"] not in RISK_STATUSES:
        raise ValueError("Choose a supported risk status")
    if item["Inherent Impact"] and item["Inherent Impact"] not in IMPACTS:
        raise ValueError("Choose a supported inherent impact")
    if item["Inherent Likelihood"] and item["Inherent Likelihood"] not in LIKELIHOODS:
        raise ValueError("Choose a supported inherent likelihood")
    if item["Residual Impact"] and item["Residual Impact"] not in IMPACTS:
        raise ValueError("Choose a supported residual impact")
    if (
        item["Residual Likelihood"]
        and item["Residual Likelihood"] not in LIKELIHOODS
    ):
        raise ValueError("Choose a supported residual likelihood")
    if item["Suggested Priority"] and item["Suggested Priority"] not in PRIORITIES:
        raise ValueError("Maester suggested priority must be P1, P2, P3, or P4")
    if item["Approved Priority"] and item["Approved Priority"] not in PRIORITIES:
        raise ValueError("Approved priority must be P1, P2, P3, or P4")
    if (
        item["Treatment Response"]
        and item["Treatment Response"] not in TREATMENT_RESPONSES
    ):
        raise ValueError("Choose a supported treatment response")
    for field in _DATE_FIELDS:
        value = item[field]
        if value:
            try:
                date.fromisoformat(value)
            except ValueError as error:
                raise ValueError(f"{field} must use YYYY-MM-DD") from error

    status = item["Risk Status"]
    if status == "Not a Risk":
        if not item["Decision Notes"]:
            raise ValueError("Add a decision note explaining why this is not a risk")
        return
    if status in _REVIEW_STATUSES:
        if not item["Risk Statement"]:
            raise ValueError("Add a cause-event-impact risk statement before assessment")
        if not item["Affected Scope"]:
            raise ValueError("Describe the affected service or scope before assessment")
        if item["Assessment Confidence"] not in {"Confirmed", "Likely"}:
            raise ValueError("Confirm evidence confidence before promoting this finding")
        if (
            item["Inherent Impact"] not in IMPACTS
            or item["Inherent Likelihood"] not in LIKELIHOODS
        ):
            raise ValueError("Assess inherent impact and likelihood before promotion")
        if not item["Owner"]:
            raise ValueError("Assign an accountable owner before promotion")
        if not item["Evidence"] or not item["Evidence Date"]:
            raise ValueError("Add dated evidence before promoting or closing a risk")
        if not item["Review Date"]:
            raise ValueError("Set the next review date for an assessed risk")
    if (
        status in {"Open", "Treatment Planned", "Reopened"}
        and item["Approved Priority"] not in PRIORITIES
    ):
        raise ValueError("Set an owner-approved P1-P4 priority before opening treatment")
    if status == "Treatment Planned":
        if item["Treatment Response"] not in {"Avoid", "Mitigate", "Transfer"}:
            raise ValueError("Choose a treatment response for the planned treatment")
        if not item["Treatment Plan"] or not item["Target Date"]:
            raise ValueError("Add the treatment plan and target date")
    if status == "Accepted":
        if item["Treatment Response"] != "Accept":
            raise ValueError("Set the treatment response to Accept")
        if not all(
            item[field]
            for field in (
                "Accepted By",
                "Acceptance Date",
                "Acceptance Rationale",
                "Review Date",
            )
        ):
            raise ValueError("Accepted risks require approver, rationale, and review dates")
        if not item["Residual Impact"] or not item["Residual Likelihood"]:
            raise ValueError("Assess residual risk before accepting the risk")
    if status in {"Mitigated - Verify", "Closed"} and not item["Evidence"]:
        raise ValueError("Add validation evidence before mitigation or closure")
    if status == "Mitigated - Verify" and (
        not item["Residual Impact"] or not item["Residual Likelihood"]
    ):
        raise ValueError("Assess residual impact and likelihood before verification")


def render_risk_table(rows: list[dict[str, str]]) -> list[str]:
    output = [
        "| " + " | ".join(RISK_HEADERS) + " |",
        "| " + " | ".join("---" for _ in RISK_HEADERS) + " |",
    ]
    for row in rows:
        cells = [
            re.sub(r"[\r\n]+", " ", row.get(header, "")).replace("|", r"\|").strip()
            for header in RISK_HEADERS
        ]
        output.append("| " + " | ".join(cells) + " |")
    return output


def render_risk_register_block(
    rows: list[dict[str, str]],
    latest_source: str = "",
) -> list[str]:
    candidates = sorted(
        (row for row in rows if row["Risk Status"] == "Needs Assessment"),
        key=lambda row: row["Risk ID"],
    )
    risks = sorted(
        (
            row
            for row in rows
            if row["Risk Status"] not in {"Needs Assessment", "Not a Risk", "Closed"}
        ),
        key=lambda row: row["Risk ID"],
    )
    closed = sorted(
        (
            row
            for row in rows
            if row["Risk Status"] in {"Closed", "Not a Risk"}
        ),
        key=lambda row: row["Risk ID"],
    )
    lines = [
        "# Findings for Risk Review",
        "",
        "Imported checks are candidates, not confirmed risks. Review applicability and evidence, then document a cause-event-impact statement before promoting a finding.",
        "",
        *render_risk_table(candidates),
        "",
        "# Assessed Risks",
        "",
        "Open, treatment planned, accepted, and mitigation-verification items are tracked here. A passing Maester result is evidence for review; it does not close a risk automatically.",
        "",
        *render_risk_table(risks),
        "",
        "# Closed or Dismissed",
        "",
        *render_risk_table(closed),
    ]
    if latest_source:
        lines.extend(["", latest_source])
    return lines
