#!/usr/bin/env python3
"""Serve a local, editable remediation dashboard for a tenant tracker."""

from __future__ import annotations

import argparse
import html
import json
import posixpath
import re
import sys
import threading
from datetime import date
from email import policy
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from pathlib import PurePosixPath
from urllib.parse import parse_qs, quote, unquote, urlparse

from priority_summary import AREA_CATEGORIES, update_priority_summary
from risk_register import (
    CONFIDENCE_LEVELS,
    EDITABLE_FIELDS as RISK_EDITABLE_FIELDS,
    IMPACTS,
    LIKELIHOODS,
    MAX_LENGTHS as RISK_MAX_LENGTHS,
    PRIORITIES as RISK_PRIORITIES,
    RISK_STATUSES,
    TREATMENT_RESPONSES,
    create_risk_row,
    load_risk_register,
    normalize_risk_row,
    save_risk_register,
    validate_risk_item,
)

ROOT = Path(__file__).resolve().parents[1]
TENANTS = ROOT / "Brownfield" / "Tenants"
START = "<!-- MAESTER-MANAGED:START -->"
END = "<!-- MAESTER-MANAGED:END -->"
PRIORITIES = ("P1", "P2", "P3", "P4")
STATUSES = ("Not Started", "In Progress", "Validation Pending", "Complete", "Reopened")
EDITABLE_FIELDS = {
    "Category": "category",
    "Suggested Priority": "priority",
    "Owner": "owner",
    "Status": "status",
    "Target Date": "targetDate",
    "Validation Evidence": "evidence",
}
MAX_UPLOAD_BYTES = 8 * 1024 * 1024
MAX_DISCOVERY_DOCUMENT_BYTES = 1024 * 1024
MAX_DISCOVERY_REQUEST_BYTES = MAX_DISCOVERY_DOCUMENT_BYTES + 64 * 1024
MAX_REQUEST_BYTES = MAX_UPLOAD_BYTES + 64 * 1024
MAX_JSON_REQUEST_BYTES = 32 * 1024
LOCK = threading.RLock()
DOC_AREAS = {"Brownfield", "Greenfield"}
DOC_ROOTS = {"Brownfield", "Greenfield", "Shared", "Tools"}
EXCLUDED_DOC_DIRS = {"Tenants", "Results", "Evidence"}


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--tenant-key",
        help="Tenant folder name under Brownfield/Tenants (auto-selected if there is only one)",
    )
    parser.add_argument("--port", type=int, default=8765)
    return parser.parse_args()


def resolve_tracker(tenant_key: str | None) -> Path:
    if tenant_key:
        return resolve_tenant_tracker(tenant_key)
    else:
        tenants = available_tenants()
        if len(tenants) != 1:
            raise ValueError(
                "Specify --tenant-key; automatic selection requires exactly one tenant with a remediation tracker"
            )
        return tenants[0][1]


def resolve_tenant_tracker(tenant_key: str, tenants_root: Path = TENANTS) -> Path:
    if not isinstance(tenant_key, str):
        raise ValueError("Invalid tenant key")
    key = re.sub(r"[^A-Za-z0-9.-]+", "-", tenant_key).strip(".-").lower()
    if not key:
        raise ValueError("Invalid tenant key")
    tenants_path = tenants_root.resolve()
    tenant = (tenants_path / key).resolve()
    if tenant.parent != tenants_path:
        raise ValueError("Tenant folder must be directly under Brownfield/Tenants")
    tracker = tenant / "Assessments" / "Remediation-Tracker.md"
    if not tracker.is_file():
        raise FileNotFoundError(f"Remediation tracker not found for tenant '{key}'")
    return tracker


def available_tenants(tenants_root: Path = TENANTS) -> list[tuple[str, Path]]:
    tenants = []
    for tenant in sorted(path for path in tenants_root.glob("*") if path.is_dir()):
        tracker = tenant / "Assessments" / "Remediation-Tracker.md"
        if tracker.is_file():
            tenants.append((tenant.name, tracker))
    return tenants


def resolve_tenant_document(
    tenant_key: str,
    view: str,
    tenants_root: Path = TENANTS,
) -> Path:
    documents = {
        "current": "Current-State-vs-Target-State.md",
        "risk": "Risk-Register.md",
    }
    if view not in documents:
        raise ValueError("Tenant document must be current or risk")
    tracker = resolve_tenant_tracker(tenant_key, tenants_root)
    document = tracker.parent / documents[view]
    if not document.is_file():
        raise FileNotFoundError(f"Tenant {view} document not found for '{tenant_key}'")
    return document


def discovery_template_paths() -> list[Path]:
    directory = ROOT / "Brownfield" / "Discovery"
    templates = sorted(directory.glob("*.md"))
    if not templates:
        raise FileNotFoundError(f"Discovery templates not found: {directory}")
    return templates


def resolve_tenant_discovery_directory(
    tenant_key: str,
    tenants_root: Path = TENANTS,
) -> Path:
    tracker = resolve_tenant_tracker(tenant_key, tenants_root)
    tenant_root = tracker.parent.parent
    directory = tenant_root / "Discovery"
    directory.mkdir(parents=True, exist_ok=True)
    for template in discovery_template_paths():
        target = directory / template.name
        if not target.exists():
            target.write_text(template.read_text(encoding="utf-8"), encoding="utf-8")
    return directory


def resolve_tenant_discovery_document(
    tenant_key: str,
    name: str,
    tenants_root: Path = TENANTS,
) -> Path:
    if not isinstance(name, str):
        raise ValueError("Choose a supported tenant discovery document")
    templates = {path.name for path in discovery_template_paths()}
    if name not in templates:
        raise ValueError("Choose a supported tenant discovery document")
    directory = resolve_tenant_discovery_directory(tenant_key, tenants_root)
    return directory / name


def save_discovery_document(
    tenant_key: str,
    name: str,
    content: str,
    tenants_root: Path = TENANTS,
) -> Path:
    if not isinstance(content, str):
        raise ValueError("Discovery document content must be text")
    if len(content.encode("utf-8")) > MAX_DISCOVERY_DOCUMENT_BYTES:
        raise ValueError("Discovery document must be 1 MB or smaller")
    path = resolve_tenant_discovery_document(tenant_key, name, tenants_root)
    temporary = path.with_suffix(".md.tmp")
    temporary.write_text(content, encoding="utf-8")
    temporary.replace(path)
    return path


def split_markdown_row(line: str) -> list[str]:
    value = line.strip()
    if value.startswith("|"):
        value = value[1:]
    if value.endswith("|"):
        value = value[:-1]
    cells = []
    current = []
    escaped = False
    for character in value:
        if escaped:
            current.append(character)
            escaped = False
        elif character == "\\":
            escaped = True
        elif character == "|":
            cells.append("".join(current).strip())
            current = []
        else:
            current.append(character)
    if escaped:
        current.append("\\")
    cells.append("".join(current).strip())
    return cells


def markdown_cell(value: str) -> str:
    return re.sub(r"[\r\n]+", " ", str(value)).replace("|", r"\|").strip()


def find_managed_table(lines: list[str]):
    try:
        start = next(index for index, line in enumerate(lines) if line.strip() == START)
        end = next(
            index
            for index in range(start + 1, len(lines))
            if lines[index].strip() == END
        )
    except StopIteration as error:
        raise ValueError("Tracker is missing its Maester-managed section") from error

    header_index = None
    for index in range(start + 1, end):
        if lines[index].startswith("|") and "Maester Test ID" in lines[index]:
            header_index = index
            break
    if header_index is None or header_index + 1 >= end:
        raise ValueError("Tracker is missing the managed remediation table")

    headers = split_markdown_row(lines[header_index])
    row_indices = []
    rows = []
    for index in range(header_index + 2, end):
        if not lines[index].startswith("|"):
            break
        cells = split_markdown_row(lines[index])
        if len(cells) != len(headers):
            continue
        row_indices.append(index)
        rows.append(dict(zip(headers, cells)))
    return start, end, header_index, headers, row_indices, rows


def load_tracker(tracker: Path):
    text = tracker.read_text(encoding="utf-8")
    lines = text.splitlines()
    _, _, _, _, _, rows = find_managed_table(lines)
    items = []
    for row in rows:
        items.append({
            "testId": row.get("Maester Test ID", ""),
            "findingId": row.get("Finding ID", ""),
            "riskId": row.get("Risk ID", ""),
            "title": row.get("Finding", ""),
            "category": row.get("Category", "Unassigned / Other"),
            "categorySource": row.get("Category Source", "Automatic"),
            "priority": row.get("Suggested Priority", "P4"),
            "owner": row.get("Owner", ""),
            "status": row.get("Status", ""),
            "targetDate": row.get("Target Date", ""),
            "evidence": row.get("Validation Evidence", ""),
            "latestResult": row.get("Latest Maester Result", ""),
            "reference": row.get("Reference", ""),
        })
    return text, lines, items


def list_documents(area: str) -> list[dict[str, str]]:
    if area not in DOC_AREAS:
        raise ValueError("Documentation area must be Brownfield or Greenfield")

    documents = []
    for path in sorted((ROOT / area).rglob("*.md")):
        relative = path.relative_to(ROOT)
        if any(part in EXCLUDED_DOC_DIRS for part in relative.parts):
            continue
        try:
            path = resolve_document(relative.as_posix())
        except (FileNotFoundError, ValueError):
            continue
        title = next(
            (
                line.lstrip("#").strip()
                for line in path.read_text(encoding="utf-8").splitlines()
                if line.startswith("#")
            ),
            path.stem.replace("-", " "),
        )
        documents.append({
            "path": relative.as_posix(),
            "title": title,
            "group": path.parent.relative_to(ROOT / area).as_posix()
            if path.parent != ROOT / area
            else "Overview",
        })
    return documents


def resolve_document(document_path: str) -> Path:
    if not document_path or "\\" in document_path:
        raise ValueError("Invalid documentation path")
    relative = PurePosixPath(document_path)
    if relative.is_absolute() or not relative.parts or relative.parts[0] not in DOC_ROOTS:
        raise ValueError("Documentation path is outside the allowed repository areas")
    if any(part in {"", ".", ".."} or part in EXCLUDED_DOC_DIRS for part in relative.parts):
        raise ValueError("Documentation path is outside the allowed repository areas")

    path = (ROOT / Path(*relative.parts)).resolve()
    try:
        resolved_relative = path.relative_to(ROOT.resolve())
    except ValueError as error:
        raise ValueError("Documentation path is outside the repository") from error
    if (
        not resolved_relative.parts
        or resolved_relative.parts[0] not in DOC_ROOTS
        or any(part in EXCLUDED_DOC_DIRS for part in resolved_relative.parts)
    ):
        raise ValueError("Documentation path is outside the allowed repository areas")
    if path.is_dir():
        path = path / "README.md"
    if path.suffix.lower() != ".md" or not path.is_file():
        raise FileNotFoundError(f"Markdown document not found: {document_path}")
    return path


def inline_markdown(value: str, source_path: Path) -> str:
    value = re.sub(
        r"<!-- MAESTER-CURRENT-STATE:START -->(.*?)"
        r"<!-- MAESTER-CURRENT-STATE:END -->",
        r"\1",
        value,
        flags=re.DOTALL,
    )
    value = re.sub(
        r"<!-- REMEDIATION-PRIORITY-SUMMARY:(?:START|END) -->",
        "",
        value,
    )
    escaped = html.escape(value, quote=False)
    placeholders: list[str] = []

    def preserve(markup: str) -> str:
        placeholders.append(markup)
        return f"\x00{len(placeholders) - 1}\x00"

    escaped = re.sub(
        r"`([^`]+)`",
        lambda match: preserve(f"<code>{html.escape(match.group(1))}</code>"),
        escaped,
    )

    def render_link(match: re.Match) -> str:
        label = html.escape(match.group(1), quote=False)
        destination = html.unescape(match.group(2).strip())
        if destination.startswith(("https://", "http://", "mailto:")):
            href = destination
            extra = ' target="_blank" rel="noopener noreferrer"'
        else:
            target, separator, fragment = destination.partition("#")
            if not target:
                return label
            try:
                source_directory = source_path.parent.relative_to(ROOT).as_posix()
            except ValueError:
                return label
            resolved_target = posixpath.normpath(
                posixpath.join(
                    source_directory,
                    unquote(target),
                )
            )
            try:
                resolved = resolve_document(resolved_target)
            except (ValueError, FileNotFoundError):
                return label
            href = f"/api/document?path={quote(resolved.relative_to(ROOT).as_posix(), safe='/')}"
            if separator:
                href += f"#{quote(fragment)}"
            extra = ""
        return preserve(f'<a href="{html.escape(href, quote=True)}"{extra}>{label}</a>')

    escaped = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", render_link, escaped)
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", escaped)
    for index, markup in enumerate(placeholders):
        escaped = escaped.replace(f"\x00{index}\x00", markup)
    return escaped


def render_markdown(text: str, source_path: Path) -> str:
    text = re.sub(
        r"<!-- MAESTER-CURRENT-STATE:START -->(.*?)"
        r"<!-- MAESTER-CURRENT-STATE:END -->",
        r"\1",
        text,
        flags=re.DOTALL,
    )
    text = re.sub(
        r"<!-- (?:DISCOVERY-AUTO|DISCOVERY-FIELD|DISCOVERY-REVIEW|MAESTER-MANAGED):(?:START|END) -->",
        "",
        text,
    )
    output: list[str] = []
    paragraph: list[str] = []
    table_rows: list[list[str]] = []
    code_lines: list[str] | None = None
    code_language = ""
    fence_length = 0
    fence_indent = 0

    def flush_paragraph() -> None:
        if paragraph:
            output.append(
                "<p>" + "<br>\n".join(
                    inline_markdown(line, source_path) for line in paragraph
                ) + "</p>"
            )
            paragraph.clear()

    def flush_table() -> None:
        if not table_rows:
            return
        output.append("<table>")
        for row_index, cells in enumerate(table_rows):
            tag = "th" if row_index == 0 else "td"
            output.append(
                "<tr>" + "".join(
                    f"<{tag}>{inline_markdown(cell, source_path)}</{tag}>"
                    for cell in cells
                ) + "</tr>"
            )
        output.append("</table>")
        table_rows.clear()

    lines = text.splitlines()
    list_pattern = re.compile(r"^( {0,3})([-*+]|\d{1,9}[.)])( +)(.*)$")
    index = 0
    while index < len(lines):
        line = lines[index]
        index += 1
        if code_lines is not None:
            if re.fullmatch(r" {0,3}`{" + str(fence_length) + r",}\s*", line):
                language = f' class="language-{html.escape(code_language, quote=True)}"' if code_language else ""
                output.append(
                    f"<pre><code{language}>{html.escape(chr(10).join(code_lines))}</code></pre>"
                )
                code_lines = None
                code_language = ""
            else:
                spaces = len(line) - len(line.lstrip(" "))
                code_lines.append(line[min(spaces, fence_indent):])
            continue

        fence = re.match(r"^( {0,3})(`{3,})([^`]*)$", line)
        if fence:
            flush_paragraph()
            flush_table()
            fence_indent = len(fence.group(1))
            fence_length = len(fence.group(2))
            code_language = fence.group(3).strip()
            code_lines = []
            continue

        if line.startswith("|") and line.endswith("|"):
            flush_paragraph()
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            if all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells):
                continue
            table_rows.append(cells)
            continue
        flush_table()

        heading = re.match(r"^(#{1,6})\s+(.+)$", line)
        if heading:
            flush_paragraph()
            level = len(heading.group(1))
            content = inline_markdown(heading.group(2), source_path)
            output.append(f"<h{level}>{content}</h{level}>")
            continue

        item = list_pattern.match(line)
        if item:
            flush_paragraph()
            indent = len(item.group(1))
            marker = item.group(2)
            ordered = marker[0].isdigit()
            tag = "ol" if ordered else "ul"
            start = int(marker[:-1]) if ordered else 1
            start_attribute = f' start="{start}"' if ordered and start != 1 else ""
            output.append(f"<{tag}{start_attribute}>")
            while item:
                content_indent = len(item.group(1) + item.group(2) + item.group(3))
                item_lines = [item.group(4)]
                while index < len(lines):
                    continuation = lines[index]
                    if not continuation.strip():
                        item_lines.append("")
                        index += 1
                    elif len(continuation) - len(continuation.lstrip(" ")) >= content_indent:
                        item_lines.append(continuation[content_indent:])
                        index += 1
                    else:
                        break
                item_html = render_markdown("\n".join(item_lines), source_path)
                output.append(f"<li>{item_html}</li>")
                item = list_pattern.match(lines[index]) if index < len(lines) else None
                if (
                    not item
                    or len(item.group(1)) != indent
                    or item.group(2)[0].isdigit() != ordered
                    or (ordered and item.group(2)[-1] != marker[-1])
                    or (not ordered and item.group(2) != marker)
                ):
                    break
                index += 1
            output.append(f"</{tag}>")
            continue

        if line.startswith(">"):
            flush_paragraph()
            output.append(
                f"<blockquote>{inline_markdown(line[1:].strip(), source_path)}</blockquote>"
            )
        elif not line.strip():
            flush_paragraph()
        else:
            paragraph.append(line)

    flush_paragraph()
    flush_table()
    if code_lines is not None:
        output.append(f"<pre><code>{html.escape(chr(10).join(code_lines))}</code></pre>")
    return "\n".join(output)


def update_summary(lines: list[str], items: list[dict]) -> None:
    heading = next(
        (index for index, line in enumerate(lines) if line.strip() == "## Summary"),
        None,
    )
    if heading is None:
        return
    table_start = next(
        (index for index in range(heading + 1, len(lines)) if lines[index].startswith("|")),
        None,
    )
    if table_start is None:
        return
    table_end = table_start
    while table_end < len(lines) and lines[table_end].startswith("|"):
        table_end += 1

    counts = {
        priority: {"Total": 0, "Open": 0, "In Progress": 0, "Validation Pending": 0, "Complete": 0}
        for priority in PRIORITIES
    }
    for item in items:
        priority = item["priority"]
        if priority not in counts:
            continue
        row = counts[priority]
        row["Total"] += 1
        if item["status"] in {"Complete", "Closed"}:
            row["Complete"] += 1
        elif item["status"] == "In Progress":
            row["In Progress"] += 1
        elif item["status"] == "Validation Pending":
            row["Validation Pending"] += 1
        else:
            row["Open"] += 1

    headers = ["Priority", "Total", "Open", "In Progress", "Validation Pending", "Complete"]
    table = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for priority in PRIORITIES:
        table.append(
            "| "
            + " | ".join([priority] + [str(counts[priority][name]) for name in headers[1:]])
            + " |"
        )
    lines[table_start:table_end] = table


def save_item(tracker: Path, test_id: str, changes: dict) -> list[dict]:
    with LOCK:
        _, lines, items = load_tracker(tracker)
        _, _, _, headers, row_indices, rows = find_managed_table(lines)
        item_index = next(
            (index for index, row in enumerate(rows) if row.get("Maester Test ID") == test_id),
            None,
        )
        if item_index is None:
            raise KeyError(f"Unknown Maester Test ID: {test_id}")

        updates = {}
        category_source_manual = False
        for markdown_name, api_name in EDITABLE_FIELDS.items():
            if api_name not in changes:
                continue
            value = str(changes[api_name]).strip()
            if len(value) > (1000 if api_name == "evidence" else 160):
                raise ValueError(f"{api_name} is too long")
            if api_name == "priority" and value not in PRIORITIES:
                raise ValueError("Priority must be P1, P2, P3, or P4")
            if api_name == "category" and value not in AREA_CATEGORIES:
                raise ValueError("Choose a supported remediation category")
            if (
                api_name == "category"
                and value != rows[item_index].get(markdown_name, "")
            ):
                if "Category Source" not in headers:
                    raise ValueError(
                        "Import Maester results to add category support before changing a category"
                    )
                category_source_manual = True
            if api_name == "status" and value not in STATUSES:
                raise ValueError("Unsupported remediation status")
            if api_name == "targetDate" and value:
                try:
                    date.fromisoformat(value)
                except ValueError as error:
                    raise ValueError("Target date must use YYYY-MM-DD") from error
            updates[markdown_name] = markdown_cell(value)

        rows[item_index].update(updates)
        if category_source_manual:
            rows[item_index]["Category Source"] = "Manual"
        row_index = row_indices[item_index]
        lines[row_index] = "| " + " | ".join(
            markdown_cell(rows[item_index].get(header, "")) for header in headers
        ) + " |"

        items[item_index].update({
            EDITABLE_FIELDS[markdown_name]: value
            for markdown_name, value in updates.items()
        })
        if category_source_manual:
            items[item_index]["categorySource"] = "Manual"
        update_summary(lines, items)
        temporary = tracker.with_suffix(".md.tmp")
        temporary.write_text("\n".join(lines) + "\n", encoding="utf-8")
        temporary.replace(tracker)
        updated_items = load_tracker(tracker)[2]
        update_priority_summary(
            tracker.parent / "Current-State-vs-Target-State.md",
            (
                (item["category"], item["priority"], item["status"])
                for item in updated_items
            ),
        )
        return updated_items


def _risk_item_response(row: dict[str, str]) -> dict[str, str]:
    return {
        "riskId": row["Risk ID"],
        "testId": row["Maester Test ID"],
        "finding": row["Finding"],
        "category": row["Category"],
        "categorySource": row["Category Source"],
        "riskStatement": row["Risk Statement"],
        "affectedScope": row["Affected Scope"],
        "assessmentConfidence": row["Assessment Confidence"],
        "latestResult": row["Latest Result"],
        "severity": row["Maester Severity"],
        "suggestedPriority": row["Suggested Priority"],
        "approvedPriority": row["Approved Priority"],
        "inherentImpact": row["Inherent Impact"],
        "inherentLikelihood": row["Inherent Likelihood"],
        "inherentScore": row["Inherent Score"],
        "inherentRating": row["Inherent Rating"],
        "existingControls": row["Existing Controls"],
        "residualImpact": row["Residual Impact"],
        "residualLikelihood": row["Residual Likelihood"],
        "residualScore": row["Residual Score"],
        "residualRating": row["Residual Rating"],
        "treatmentResponse": row["Treatment Response"],
        "treatmentPlan": row["Treatment Plan"],
        "owner": row["Owner"],
        "targetDate": row["Target Date"],
        "status": row["Risk Status"],
        "reviewDate": row["Review Date"],
        "acceptedBy": row["Accepted By"],
        "acceptanceDate": row["Acceptance Date"],
        "acceptanceRationale": row["Acceptance Rationale"],
        "decisionNotes": row["Decision Notes"],
        "consolidatedUnder": row["Consolidated Under"],
        "evidence": row["Evidence"],
        "evidenceDate": row["Evidence Date"],
        "remediationId": row["Remediation ID"],
        "firstSeen": row["First Seen"],
        "lastSeen": row["Last Seen"],
        "reference": row["Reference"],
    }


def load_risk_items(risk_path: Path) -> list[dict[str, str]]:
    _, _, rows, _ = load_risk_register(risk_path)
    return [
        _risk_item_response(row)
        for row in sorted(rows.values(), key=lambda item: item["Risk ID"])
    ]


def save_risk_item(
    risk_path: Path,
    risk_id: str,
    changes: dict,
) -> list[dict[str, str]]:
    with LOCK:
        _, _, rows, latest_source = load_risk_register(risk_path)
        if risk_id not in rows:
            raise KeyError(f"Unknown Risk ID: {risk_id}")
        item = rows[risk_id]
        previous_category = item["Category"]
        previous_consolidation = item["Consolidated Under"]
        updates = {}
        for api_name, markdown_name in RISK_EDITABLE_FIELDS.items():
            if api_name not in changes:
                continue
            value = str(changes[api_name]).strip()
            if len(value) > RISK_MAX_LENGTHS.get(api_name, 160):
                raise ValueError(f"{api_name} is too long")
            if api_name in {
                "riskStatement",
                "existingControls",
                "treatmentPlan",
                "acceptanceRationale",
                "decisionNotes",
                "evidence",
            }:
                value = markdown_cell(value)
            updates[markdown_name] = value
        item.update(updates)
        if item["Category"] != previous_category:
            item["Category Source"] = "Manual"
        item = normalize_risk_row(item)
        if (
            item["Consolidated Under"]
            and item["Consolidated Under"] != previous_consolidation
        ):
            target = rows.get(item["Consolidated Under"])
            if (
                item["Consolidated Under"] == risk_id
                or target is None
                or target["Risk Status"] in {
                "Needs Assessment",
                "Not a Risk",
                "Closed",
                }
            ):
                raise ValueError("Choose an existing assessed risk to consolidate under")
        validate_risk_item(item)
        rows[risk_id] = item
        save_risk_register(risk_path, list(rows.values()), latest_source)
        return load_risk_items(risk_path)


def create_risk_item(
    risk_path: Path,
    category: str = "Unassigned / Other",
) -> list[dict[str, str]]:
    with LOCK:
        _, _, rows, latest_source = load_risk_register(risk_path)
        item = create_risk_row(category)
        if item["Risk ID"] in rows:
            raise ValueError("A risk with this identifier already exists")
        rows[item["Risk ID"]] = item
        save_risk_register(risk_path, list(rows.values()), latest_source)
        return load_risk_items(risk_path)


def safe_upload_filename(filename: str) -> str:
    filename = filename.replace("\\", "/").rsplit("/", 1)[-1]
    filename = re.sub(r"[^A-Za-z0-9._-]+", "_", filename).strip(".-_")
    if not filename:
        raise ValueError("Choose a file with a valid name")
    return filename[:180]


def save_evidence(tracker: Path, test_id: str, filename: str, content: bytes) -> list[dict]:
    if len(content) > MAX_UPLOAD_BYTES:
        raise ValueError("Evidence files must be 8 MB or smaller")

    with LOCK:
        return _save_evidence_locked(tracker, test_id, filename, content)


def _save_evidence_locked(
    tracker: Path,
    test_id: str,
    filename: str,
    content: bytes,
) -> list[dict]:
    _, _, items = load_tracker(tracker)
    if not any(item["testId"] == test_id for item in items):
        raise KeyError(f"Unknown Maester Test ID: {test_id}")

    slug = re.sub(r"[^A-Za-z0-9]+", "-", test_id).strip("-")
    tenant_root = tracker.parent.parent
    evidence_root = tenant_root / "Evidence"
    evidence_root.mkdir(parents=True, exist_ok=True)
    if evidence_root.resolve().parent != tenant_root.resolve():
        raise ValueError("Evidence directory must remain inside the tenant folder")

    evidence_folder = evidence_root / f"REM-MAE-{slug}"
    evidence_folder.mkdir(exist_ok=True)
    if evidence_folder.resolve().parent != evidence_root.resolve():
        raise ValueError("Remediation evidence folder must remain inside Evidence")

    safe_name = safe_upload_filename(filename)
    path = evidence_folder / safe_name
    stem, suffix = path.stem, path.suffix
    counter = 2
    while True:
        try:
            with path.open("xb") as evidence_file:
                evidence_file.write(content)
            break
        except FileExistsError:
            path = evidence_folder / f"{stem}-{counter}{suffix}"
            counter += 1

    relative_link = f"[{path.name}](../Evidence/REM-MAE-{slug}/{path.name})"
    current_evidence = next(item["evidence"] for item in items if item["testId"] == test_id)
    evidence = f"{current_evidence} <br> {relative_link}" if current_evidence else relative_link
    try:
        return save_item(tracker, test_id, {"evidence": evidence})
    except (OSError, ValueError, KeyError):
        path.unlink(missing_ok=True)
        raise


HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Remediation Tracker</title>
<style>
:root{color-scheme:light;--ink:#172b4d;--muted:#5e6c84;--line:#dfe1e6;--blue:#0052cc;--bg:#f4f5f7;--white:#fff}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
header{background:#fff;border-bottom:1px solid var(--line);padding:16px 24px;position:sticky;top:0;z-index:2}
h1{font-size:21px;margin:0 0 4px}header p{margin:0;color:var(--muted)}
.tabs{display:flex;gap:6px;margin-top:12px}.tabs button{background:#fff;border-color:transparent;color:var(--muted)}.tabs button[aria-selected=true]{background:#e9f2ff;color:#0747a6;border-color:#b3d4ff}
main{max-width:1450px;margin:20px auto;padding:0 18px;display:grid;grid-template-columns:minmax(0,1.7fr) minmax(330px,.8fr);gap:18px}
#dashboardMain{display:block}.tenant-controls{display:flex;align-items:center;gap:14px;flex-wrap:wrap;padding:10px 14px;margin-bottom:16px}.tenant-picker{display:flex;align-items:center;gap:8px;font-weight:600}.tenant-picker select{min-width:220px;max-width:min(420px,80vw)}.tenant-tabs{display:flex;gap:4px;flex-wrap:wrap}.tenant-tabs button{background:#fff;border-color:transparent;color:var(--muted);padding:7px 10px}.tenant-tabs button[aria-selected=true]{background:#e9f2ff;color:#0747a6;border-color:#b3d4ff}.remediation-workspace,.risk-workspace{display:grid;grid-template-columns:minmax(0,1.7fr) minmax(330px,.8fr);gap:18px}.tenant-document{padding:clamp(18px,4vw,48px)}.discovery-workspace{padding:14px}.discovery-workspace textarea{width:100%;min-height:45vh;resize:vertical;font:13px/1.5 ui-monospace,SFMono-Regular,Menlo,monospace}.card.discovery-preview{margin-top:14px;max-height:55vh;overflow:auto}
#docsPage{display:block;max-width:1450px;margin:20px auto;padding:0 18px}.docs-layout{display:flex;flex-direction:column;gap:12px;align-items:stretch}
.card{background:var(--white);border:1px solid var(--line);border-radius:8px;overflow:hidden}
.toolbar{display:flex;gap:8px;padding:12px;border-bottom:1px solid var(--line);flex-wrap:wrap}
input,select,textarea,button{font:inherit;border:1px solid #b3bac5;border-radius:5px;padding:8px;background:#fff;color:var(--ink)}
input[type=search]{flex:1;min-width:190px}button{background:var(--blue);border-color:var(--blue);color:#fff;font-weight:600;cursor:pointer}button:disabled{opacity:.55;cursor:default}
.stats{padding:10px 14px;color:var(--muted);border-bottom:1px solid var(--line)}
.table-wrap{overflow:auto;max-height:calc(100vh - 205px)}table{width:100%;border-collapse:collapse;min-width:760px}
th,td{text-align:left;padding:9px 10px;border-bottom:1px solid #ebecf0;vertical-align:top}
th{position:sticky;top:0;background:#fafbfc;color:var(--muted);font-size:12px;z-index:1}
tr.item{cursor:pointer}tr.item:hover{background:#f4f8ff}tr.item.selected{background:#e9f2ff}
tr.group td{background:#f4f5f7;color:#344563;font-weight:700;padding-top:12px}
.pill{display:inline-block;border-radius:12px;padding:2px 8px;background:#ebecf0;font-size:12px;white-space:nowrap}
.P1{background:#ffebe6;color:#ae2e24}.P2{background:#fff4e5;color:#974f0c}.P3{background:#e3fcef;color:#216e4e}.P4{background:#e9f2ff;color:#0747a6}
.detail{padding:16px;position:sticky;top:94px;align-self:start}.detail h2{font-size:18px;margin:0 0 4px}.meta{color:var(--muted);margin:0 0 14px}
.field{display:block;margin:12px 0}.field span{display:block;font-weight:600;margin-bottom:4px}.field input,.field select,.field textarea{width:100%}
.field textarea{min-height:76px;resize:vertical}.links{display:flex;gap:12px;margin:10px 0;color:var(--blue)}.links a{color:var(--blue);overflow-wrap:anywhere}
.hint{font-size:12px;color:var(--muted)}#message{min-height:20px;color:#216e4e;margin-top:8px}
.doc-nav{padding:10px 12px;position:relative;overflow:visible}.doc-nav input{width:min(360px,100%);margin-bottom:8px}.doc-tree{display:flex;flex-wrap:wrap;align-items:flex-start;gap:4px}.doc-folder{position:relative;flex:0 0 auto;margin:0}.doc-folder>summary{list-style:none;cursor:pointer;padding:7px 9px;border-radius:5px;font-size:13px;font-weight:650;color:#344563}.doc-folder>summary::-webkit-details-marker{display:none}.doc-folder>summary::before{content:"›";display:inline-block;width:15px;transition:transform .12s}.doc-folder[open]>summary::before{transform:rotate(90deg)}.doc-folder>summary:hover{background:#f4f5f7}.doc-folder-content{margin-left:10px;padding-left:7px;border-left:1px solid var(--line)}#docList>.doc-tree>.doc-folder>.doc-folder-content{position:absolute;top:calc(100% + 4px);left:0;z-index:6;min-width:260px;max-width:min(420px,85vw);max-height:min(65vh,620px);overflow:auto;margin:0;padding:8px;background:#fff;border:1px solid var(--line);border-radius:7px;box-shadow:0 8px 24px #172b4d26}#docList>.doc-tree>.doc-folder>.doc-folder-content .doc-folder-content{position:static;min-width:0;max-width:none;max-height:none;overflow:visible;margin-left:10px;padding:2px 0 2px 7px;background:transparent;border:0;border-left:1px solid var(--line);border-radius:0;box-shadow:none}.doc-link{display:block;width:100%;text-align:left;background:transparent;border:0;color:var(--ink);font-weight:400;padding:6px 8px;line-height:1.35;margin:1px 0}.doc-link:hover,.doc-link.selected{background:#e9f2ff;color:#0747a6}.doc-link small{display:block;color:var(--muted);font-size:10px;font-weight:400;overflow-wrap:anywhere}
.doc-content{padding:clamp(18px,4vw,48px);min-height:60vh;max-width:100%;overflow-wrap:anywhere}.doc-content h1,.doc-content h2,.doc-content h3,.doc-content h4{line-height:1.25;margin:1.5em 0 .55em}.doc-content h1:first-child{margin-top:0;font-size:30px}.doc-content h2{border-bottom:1px solid var(--line);padding-bottom:7px}.doc-content p{margin:0 0 1em}.doc-content ul,.doc-content ol{padding-left:1.6em;margin:.4em 0 1em}.doc-content li{padding:.15em 0}.doc-content li>p{margin:0}.doc-content li>p+p{margin-top:.6em}.doc-content pre{overflow:auto;background:#f4f5f7;border:1px solid var(--line);border-radius:6px;padding:14px;line-height:1.5}.doc-content code{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;background:#f4f5f7;border-radius:3px;padding:.1em .3em}.doc-content pre code{background:transparent;padding:0}.doc-content table{border-collapse:collapse;display:block;overflow:auto;margin:1em 0 1.5em}.doc-content th,.doc-content td{border:1px solid var(--line);padding:8px 10px;min-width:80px}.doc-content th{position:static;background:#f4f5f7;color:var(--ink)}.doc-content a{color:var(--blue);text-decoration:underline}.doc-content blockquote{margin:1em 0;padding:8px 14px;border-left:3px solid #b3bac5;color:var(--muted)}.doc-empty{color:var(--muted)}
.doc-content figure.mermaid-diagram{margin:1.5em 0;padding:14px;overflow:auto;border:1px solid var(--line);border-radius:8px;background:#fbfcfe}.doc-content figure.mermaid-diagram svg{display:block;max-width:none}.doc-content figure.diagram-error{border-color:#ffbdad;background:#fff7f5}
.empty{padding:24px;color:var(--muted)}[hidden]{display:none!important}@media(max-width:950px){main,.remediation-workspace{grid-template-columns:1fr}.detail{position:static}.table-wrap{max-height:55vh}.doc-content{padding:22px}}
</style>
</head>
<body>
<header><h1>Microsoft 365 workspace</h1><p>Remediation tracking and repository guidance, served locally from this checkout.</p>
 <nav class="tabs" aria-label="Workspace sections">
  <button type="button" class="view-tab" data-view="remediation" aria-selected="true">Remediation</button>
  <button type="button" class="view-tab" data-view="Brownfield" aria-selected="false">Brownfield docs</button>
  <button type="button" class="view-tab" data-view="Greenfield" aria-selected="false">Greenfield docs</button>
 </nav>
</header>
<main id="dashboardMain">
  <section class="card tenant-controls">
    <label class="tenant-picker" for="tenantSelect">Tenant
      <select id="tenantSelect" aria-label="Select tenant"></select>
    </label>
    <nav class="tenant-tabs" aria-label="Tenant assessment documents">
      <button type="button" class="tenant-view-tab" data-tenant-view="current" aria-selected="false">Current state vs target state</button>
      <button type="button" class="tenant-view-tab" data-tenant-view="tracker" aria-selected="true">Remediation tracker</button>
      <button type="button" class="tenant-view-tab" data-tenant-view="risk" aria-selected="false">Risk register</button>
      <button type="button" class="tenant-view-tab" data-tenant-view="discovery" aria-selected="false">Discovery assessment</button>
    </nav>
  </section>
  <section class="remediation-workspace" id="remediationWorkspace">
    <section class="card">
      <div class="toolbar">
        <input id="search" type="search" placeholder="Search finding, test ID, owner…">
        <select id="priority"><option value="">All priorities</option><option>P1</option><option>P2</option><option>P3</option><option>P4</option></select>
        <select id="status"><option value="">All statuses</option><option>Not Started</option><option>In Progress</option><option>Validation Pending</option><option>Complete</option><option>Reopened</option></select>
        <select id="category" aria-label="Filter by category"><option value="">All categories</option></select>
        <select id="groupBy" aria-label="Group remediation items"><option value="priority">Group by priority</option><option value="category">Group by category</option></select>
      </div>
      <div class="stats" id="stats">Loading tracker…</div>
      <div class="table-wrap"><table><thead><tr><th>Priority</th><th>Finding</th><th>Category</th><th>Status</th><th>Owner</th><th>Target</th></tr></thead><tbody id="rows"></tbody></table></div>
    </section>
    <aside class="card detail" id="detail"><div class="empty">Select a remediation item to see details.</div></aside>
  </section>
  <section class="risk-workspace" id="riskWorkspace" hidden>
    <section class="card">
      <div class="toolbar">
        <input id="riskSearch" type="search" placeholder="Search risk, finding, category, or owner…">
        <select id="riskStatus"><option value="">All risk statuses</option>__RISK_STATUS_OPTIONS__</select>
        <select id="riskReviewFilter"><option value="">All review dates</option><option value="overdue">Overdue review</option><option value="soon">Due within 30 days</option></select>
        <button type="button" id="addRisk">Add risk</button>
      </div>
      <div class="stats" id="riskStats">Loading risk register…</div>
      <div class="table-wrap"><table><thead><tr><th>Risk ID</th><th>Risk / finding</th><th>Inherent rating</th><th>Status</th><th>Approved priority</th><th>Owner</th><th>Review date</th></tr></thead><tbody id="riskRows"></tbody></table></div>
    </section>
    <aside class="card detail" id="riskDetail"><div class="empty">Select a risk or add a new one to edit its assessment.</div></aside>
  </section>
  <article class="card doc-content tenant-document" id="tenantDocument" hidden></article>
  <section class="card discovery-workspace" id="discoveryWorkspace" hidden>
    <div class="toolbar">
      <select id="discoveryDocument" aria-label="Select discovery document"></select>
      <button type="button" id="reloadDiscovery">Reload latest</button>
      <button type="button" id="saveDiscovery">Save discovery document</button>
    </div>
    <div class="stats" id="discoveryMessage">Select a discovery document to edit.</div>
    <label class="field" for="discoveryEditor">
      <span>Markdown source</span>
      <textarea id="discoveryEditor" aria-label="Discovery document Markdown"></textarea>
    </label>
    <article class="card doc-content discovery-preview" id="discoveryPreview">
      <p class="doc-empty">Preview appears after loading or saving a document.</p>
    </article>
  </section>
</main>
<main id="docsPage" hidden>
 <div class="docs-layout">
  <aside class="card doc-nav">
   <input id="docSearch" type="search" placeholder="Search documents…" aria-label="Search documents">
   <div id="docList" class="doc-empty">Choose a documentation section.</div>
  </aside>
  <article class="card doc-content" id="docContent"><p class="doc-empty">Select a document from the left to read it.</p></article>
 </div>
</main>
<script>
let items=[];let selectedId=null;let riskItems=[];let selectedRiskId=null;let currentTenantKey='';let currentTenantView='tracker';let currentDiscoveryName='';let currentDiscoveryContent='';let currentDocArea=null;let documents=[];let currentDocPath=null;const openDocFolders=new Set();
const byId=id=>document.getElementById(id);
function node(tag,text,className){const el=document.createElement(tag);if(text!==undefined)el.textContent=text;if(className)el.className=className;return el}
async function load(){const response=await fetch('/api/tenants');const result=await response.json();if(!response.ok)throw new Error(result.error||'Could not load tenants');const select=byId('tenantSelect');select.replaceChildren();for(const tenant of result.tenants){const option=node('option',tenant.key);option.value=tenant.key;select.append(option)}currentTenantKey=result.selected;select.value=currentTenantKey;if(!currentTenantKey)throw new Error('No tenant workspaces with remediation trackers were found');await loadTenantItems()}
async function loadTenantItems(){const response=await fetch(`/api/items?tenantKey=${encodeURIComponent(currentTenantKey)}`);const result=await response.json();if(!response.ok)throw new Error(result.error||'Could not load remediation tracker');items=result;selectedId=null;render();byId('detail').replaceChildren(node('div','Select a remediation item to see details.','empty'))}
async function loadTenantRiskItems(){const response=await fetch(`/api/risk-items?tenantKey=${encodeURIComponent(currentTenantKey)}`);const result=await response.json();if(!response.ok)throw new Error(result.error||'Could not load risk register');riskItems=result;selectedRiskId=null;renderRiskItems();byId('riskDetail').replaceChildren(node('div','Select a risk or add a new one to edit its assessment.','empty'))}
async function selectTenant(tenantKey){if(!tenantKey||tenantKey===currentTenantKey)return;currentTenantKey=tenantKey;selectedId=null;selectedRiskId=null;if(currentTenantView==='tracker'){try{await loadTenantItems()}catch(error){byId('stats').textContent=`Could not load tenant data: ${error.message}`}}else if(currentTenantView==='risk'){try{await loadTenantRiskItems()}catch(error){byId('riskStats').textContent=`Could not load risk register: ${error.message}`}}else if(currentTenantView==='discovery'){await loadDiscoveryDocuments()}else await loadTenantDocument(currentTenantView)}
function setTenantView(view){currentTenantView=view;byId('remediationWorkspace').hidden=view!=='tracker';byId('riskWorkspace').hidden=view!=='risk';byId('tenantDocument').hidden=view!=='current';byId('discoveryWorkspace').hidden=view!=='discovery';for(const tab of document.querySelectorAll('.tenant-view-tab'))tab.setAttribute('aria-selected',String(tab.dataset.tenantView===view));if(view==='tracker')loadTenantItems().catch(error=>{byId('stats').textContent=`Could not load tenant data: ${error.message}`});else if(view==='risk')loadTenantRiskItems().catch(error=>{byId('riskStats').textContent=`Could not load risk register: ${error.message}`});else if(view==='discovery')loadDiscoveryDocuments().catch(error=>{byId('discoveryMessage').textContent=`Could not load discovery documents: ${error.message}`});else loadTenantDocument(view)}
async function loadDiscoveryDocuments(){const response=await fetch(`/api/discovery-documents?tenantKey=${encodeURIComponent(currentTenantKey)}`,{cache:'no-store'});const result=await response.json();if(!response.ok)throw new Error(result.error||'Could not load discovery documents');const select=byId('discoveryDocument');select.replaceChildren();for(const document of result.documents){const option=node('option',document.title);option.value=document.name;select.append(option)}if(!result.documents.length)throw new Error('No discovery templates are available');if(!result.documents.some(document=>document.name===currentDiscoveryName))currentDiscoveryName=result.documents[0].name;select.value=currentDiscoveryName;await loadDiscoveryDocument(currentDiscoveryName)}
async function loadDiscoveryDocument(name){const response=await fetch(`/api/discovery-document?tenantKey=${encodeURIComponent(currentTenantKey)}&name=${encodeURIComponent(name)}`,{cache:'no-store'});const result=await response.json();if(!response.ok)throw new Error(result.error||'Could not load discovery document');currentDiscoveryName=result.name;currentDiscoveryContent=result.content;byId('discoveryDocument').value=result.name;byId('discoveryEditor').value=result.content;byId('discoveryPreview').innerHTML=result.html;byId('discoveryMessage').textContent=`Editing ${result.title}. Changes are saved to this tenant's Discovery folder.`}
async function reloadDiscoveryDocument(){if(byId('discoveryEditor').value!==currentDiscoveryContent&&!window.confirm('Discard unsaved edits and reload the latest discovery document?'))return;try{await loadDiscoveryDocument(currentDiscoveryName)}catch(error){byId('discoveryMessage').textContent=`Could not reload discovery document: ${error.message}`}}
async function saveDiscoveryDocument(){const button=byId('saveDiscovery');button.disabled=true;byId('discoveryMessage').textContent='Saving…';try{const response=await fetch('/api/discovery-update',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({tenantKey:currentTenantKey,name:currentDiscoveryName,content:byId('discoveryEditor').value})});const result=await response.json();if(!response.ok)throw new Error(result.error||'Could not save discovery document');currentDiscoveryContent=byId('discoveryEditor').value;byId('discoveryPreview').innerHTML=result.html;byId('discoveryMessage').textContent=`Saved ${result.title} to this tenant's Discovery folder.`}catch(error){byId('discoveryMessage').textContent=error.message}finally{button.disabled=false}}
async function loadTenantDocument(view){const article=byId('tenantDocument');article.replaceChildren(node('p','Loading tenant assessment…','doc-empty'));try{const response=await fetch(`/api/tenant-document?tenantKey=${encodeURIComponent(currentTenantKey)}&view=${encodeURIComponent(view)}`);const result=await response.json();if(!response.ok)throw new Error(result.error||'Could not load tenant assessment');article.replaceChildren();const heading=node('div',`${currentTenantKey} · ${result.title}`,'hint');heading.style.marginBottom='20px';article.append(heading);const rendered=node('div');rendered.innerHTML=result.html;article.append(rendered);renderMermaidDiagrams(rendered)}catch(error){article.replaceChildren(node('p',`Could not load tenant assessment: ${error.message}`,'doc-empty'))}}
function setView(view){const docs=view!=='remediation';byId('dashboardMain').hidden=docs;byId('docsPage').hidden=!docs;for(const tab of document.querySelectorAll('.view-tab'))tab.setAttribute('aria-selected',String(tab.dataset.view===view));if(docs&&currentDocArea!==view)loadDocuments(view)}
async function loadDocuments(area){currentDocArea=area;currentDocPath=null;byId('docContent').replaceChildren(node('p','Select a document from the left to read it.','doc-empty'));byId('docList').textContent='Loading documents…';try{const response=await fetch(`/api/docs?area=${encodeURIComponent(area)}`);const result=await response.json();if(!response.ok)throw new Error(result.error||'Could not load documents');documents=result;renderDocumentList()}catch(error){byId('docList').textContent=`Could not load documents: ${error.message}`}}
function folderTitle(value){return value.replace(/^\d+[-_ ]*/,'').replace(/[-_]+/g,' ')}
function renderDocumentList(){
 const list=byId('docList');list.replaceChildren();const query=byId('docSearch').value.toLowerCase();const matches=documents.filter(doc=>`${doc.title} ${doc.path} ${doc.group}`.toLowerCase().includes(query));if(!matches.length){list.append(node('p','No matching documents.','doc-empty'));return}
 const tree={children:new Map(),docs:[]};
 for(const doc of matches){const folders=doc.group==='Overview'?['Overview']:doc.group.split('/');let parent=tree,keyParts=[];for(const folder of folders){keyParts.push(folder);const key=keyParts.join('/');if(!parent.children.has(folder))parent.children.set(folder,{name:folder,key,children:new Map(),docs:[]});parent=parent.children.get(folder)}parent.docs.push(doc)}
 function appendFolder(folder,parentElement,isRoot=false){const details=node('details',undefined,'doc-folder');details.dataset.folderKey=folder.key;details.open=query!==''||openDocFolders.has(folder.key);details.addEventListener('toggle',()=>{if(query)return;if(details.open)openDocFolders.add(folder.key);else openDocFolders.delete(folder.key);if(isRoot&&details.open)for(const sibling of parentElement.querySelectorAll(':scope > details'))if(sibling!==details)sibling.open=false});details.append(node('summary',folderTitle(folder.name)));const content=node('div',undefined,'doc-folder-content');for(const doc of folder.docs){const button=node('button',undefined,`doc-link${doc.path===currentDocPath?' selected':''}`);button.type='button';button.append(node('span',doc.title));button.append(node('small',doc.path.replace(`${currentDocArea}/`,'')));button.addEventListener('click',()=>{const root=details.closest('#docList>.doc-tree>details');if(root){root.open=false;openDocFolders.delete(root.dataset.folderKey)}openDocument(doc.path)});content.append(button)}for(const child of folder.children.values())appendFolder(child,content);details.append(content);parentElement.append(details)}
 const treeNav=node('div',undefined,'doc-tree');const rootFolders=[...tree.children.values()].sort((a,b)=>a.name==='Overview'?-1:b.name==='Overview'?1:folderTitle(a.name).localeCompare(folderTitle(b.name)));for(const folder of rootFolders)appendFolder(folder,treeNav,true);list.append(treeNav)
}
const SVG_NS='http://www.w3.org/2000/svg';
function svgNode(tag,attributes={}){const element=document.createElementNS(SVG_NS,tag);for(const [name,value] of Object.entries(attributes))element.setAttribute(name,String(value));return element}
function svgLabel(svg,text,x,y,options={}){const lines=String(text).replace(/<br\s*\/?>/gi,'\n').split('\n');const element=svgNode('text',{x,y,'text-anchor':options.anchor||'middle','font-size':options.size||14,'font-family':'system-ui, sans-serif',fill:options.fill||'#172b4d'});const lineHeight=options.lineHeight||18;const firstY=y-((lines.length-1)*lineHeight/2);for(let i=0;i<lines.length;i++){const span=svgNode('tspan',{x,dy:i===0?firstY-y:lineHeight});span.textContent=lines[i];element.append(span)}svg.append(element)}
function parseFlowchart(source){
 const lines=source.split(/\r?\n/);const direction=(lines.find(line=>/^\s*flowchart\s+/i.test(line))||'flowchart TD').trim().split(/\s+/)[1].toUpperCase();const nodes=new Map(),edges=[],groups=[];let currentGroup=null;
 const ensure=id=>{if(!nodes.has(id))nodes.set(id,{id,label:id,shape:'rect',group:currentGroup,order:nodes.size});else if(currentGroup&&!nodes.get(id).group)nodes.get(id).group=currentGroup;return nodes.get(id)};
 for(const raw of lines){const line=raw.trim();if(!line||/^flowchart\s+/i.test(line)||line.startsWith('%%'))continue;const subgraph=line.match(/^subgraph\s+([A-Za-z0-9_-]+)(?:\s*\[([^\]]+)\])?/i);if(subgraph){currentGroup={id:subgraph[1],label:(subgraph[2]||subgraph[1]).replace(/^["']|["']$/g,'')};groups.push(currentGroup);continue}if(line==='end'){currentGroup=null;continue}
  const edge=line.match(/^([A-Za-z0-9_-]+)\s*-->\s*(?:\|([^|]+)\|\s*)?([A-Za-z0-9_-]+)(?:\s*(\[[^\]]+\]|\{[^}]+\}))?\s*$/);if(edge){ensure(edge[1]);const target=ensure(edge[3]);if(edge[4]){target.label=edge[4].slice(1,-1).replace(/^["']|["']$/g,'');target.shape=edge[4][0]==='{'?'diamond':'rect'}edges.push({from:edge[1],to:edge[3],label:edge[2]||''});continue}
  const decl=line.match(/^([A-Za-z0-9_-]+)\s*(\[[^\]]+\]|\{[^}]+\})\s*$/);if(decl){const item=ensure(decl[1]);item.label=decl[2].slice(1,-1).replace(/^["']|["']$/g,'');item.shape=decl[2][0]==='{'?'diamond':'rect';continue}
  throw new Error(`Unsupported flowchart syntax: ${line}`)
 }
 return {direction,nodes:[...nodes.values()],edges,groups}
}
function flowchartSvg(source){
 const graph=parseFlowchart(source);if(!graph.nodes.length)throw new Error('The flowchart contains no nodes');const horizontal=['LR','RL'].includes(graph.direction),rank=new Map(),outgoing=new Map(),incoming=new Map();for(const item of graph.nodes){outgoing.set(item.id,[]);incoming.set(item.id,0)}for(const edge of graph.edges){outgoing.get(edge.from).push(edge.to);incoming.set(edge.to,incoming.get(edge.to)+1)}
 const roots=graph.nodes.filter(item=>incoming.get(item.id)===0).map(item=>item.id),queue=roots.length?roots:[graph.nodes[0].id];for(const id of queue)rank.set(id,0);for(let i=0;i<queue.length;i++)for(const target of outgoing.get(queue[i]))if(!rank.has(target)){rank.set(target,rank.get(queue[i])+1);queue.push(target)}for(const item of graph.nodes)if(!rank.has(item.id))rank.set(item.id,0);
 const layers=new Map();for(const item of graph.nodes){const value=rank.get(item.id);if(!layers.has(value))layers.set(value,[]);layers.get(value).push(item)}const layerIds=[...layers.keys()].sort((a,b)=>a-b),w=190,h=68,gx=90,gy=38,m=48,positions=new Map();
 for(const layer of layerIds)layers.get(layer).forEach((item,index)=>positions.set(item.id,{x:horizontal?m+layer*(w+gx):m+index*(w+gx),y:horizontal?m+index*(h+gy):m+layer*(h+gy),w,h}));
 const largest=Math.max(...[...layers.values()].map(layer=>layer.length));const width=horizontal?2*m+layerIds.length*w+Math.max(0,layerIds.length-1)*gx:2*m+largest*w+Math.max(0,largest-1)*gx;const height=horizontal?2*m+largest*h+Math.max(0,largest-1)*gy:2*m+layerIds.length*h+Math.max(0,layerIds.length-1)*gy;
 const svg=svgNode('svg',{viewBox:`0 0 ${width} ${height}`,role:'img','aria-label':'Mermaid flowchart diagram',width,height,preserveAspectRatio:'xMinYMin meet'});const defs=svgNode('defs');const marker=svgNode('marker',{id:'flowArrow',viewBox:'0 0 10 10',refX:9,refY:5,markerWidth:7,markerHeight:7,orient:'auto'});marker.append(svgNode('path',{d:'M 0 0 L 10 5 L 0 10 z',fill:'#5e6c84'}));defs.append(marker);svg.append(defs);
 for(const group of graph.groups){const members=graph.nodes.filter(item=>item.group?.id===group.id).map(item=>positions.get(item.id));if(!members.length)continue;const minX=Math.min(...members.map(p=>p.x)),minY=Math.min(...members.map(p=>p.y)),maxX=Math.max(...members.map(p=>p.x+p.w)),maxY=Math.max(...members.map(p=>p.y+p.h));svg.append(svgNode('rect',{x:minX-18,y:minY-38,width:maxX-minX+36,height:maxY-minY+56,rx:10,fill:'#f7f9fc',stroke:'#9fb3c8','stroke-dasharray':'5 4'}));svgLabel(svg,group.label,minX+4,minY-20,{anchor:'start',size:13,fill:'#5e6c84'})}
 for(const edge of graph.edges){const a=positions.get(edge.from),b=positions.get(edge.to);let x1,y1,x2,y2;const back=rank.get(edge.to)<=rank.get(edge.from);if(horizontal){x1=back?a.x:a.x+a.w;y1=a.y+a.h/2;x2=back?b.x+b.w:b.x;y2=b.y+b.h/2}else{x1=back?a.x+a.w/2:a.x+a.w/2;y1=back?a.y+a.h/2:a.y+a.h;x2=back?b.x+b.w/2:b.x+b.w/2;y2=back?b.y+b.h/2:b.y}
  const path=back?`M ${x1} ${y1} C ${x1+25} ${y1+20}, ${x2+25} ${y2-20}, ${x2} ${y2}`:`M ${x1} ${y1} L ${x2} ${y2}`;svg.append(svgNode('path',{d:path,fill:'none',stroke:'#5e6c84','stroke-width':1.8,'marker-end':'url(#flowArrow)'}));if(edge.label)svgLabel(svg,edge.label,(x1+x2)/2,(y1+y2)/2-6,{size:12,fill:'#5e6c84'})}
 for(const item of graph.nodes){const p=positions.get(item.id);if(item.shape==='diamond')svg.append(svgNode('polygon',{points:`${p.x+p.w/2},${p.y} ${p.x+p.w},${p.y+p.h/2} ${p.x+p.w/2},${p.y+p.h} ${p.x},${p.y+p.h/2}`,fill:'#fff',stroke:'#0052cc','stroke-width':1.7}));else svg.append(svgNode('rect',{x:p.x,y:p.y,width:p.w,height:p.h,rx:8,fill:'#fff',stroke:'#0052cc','stroke-width':1.7}));svgLabel(svg,item.label,p.x+p.w/2,p.y+p.h/2,{lineHeight:17})}return svg
}
function ganttSvg(source){
 const title=source.match(/^\s*title\s+(.+)$/m)?.[1]||'Project timeline';const sections=[];let section=null;const tasks=[];
 for(const raw of source.split(/\r?\n/)){const line=raw.trim();if(/^section\s+/i.test(line)){section={name:line.replace(/^section\s+/i,'').trim(),tasks:[]};sections.push(section);continue}if(!line||/^(gantt|title|dateFormat|axisFormat|excludes)\b/i.test(line))continue;const match=line.match(/^(.+?)\s*:\s*(.+)$/);if(!match)continue;if(!section){section={name:'Timeline',tasks:[]};sections.push(section)}const fields=match[2].split(',').map(value=>value.trim());let status='';if(['done','active','crit','milestone'].includes(fields[0]))status=fields.shift();const id=fields.shift();if(!id)continue;const task={label:match[1].trim(),id,status,fields,section};section.tasks.push(task);tasks.push(task)}
 if(!tasks.length)throw new Error('The Gantt diagram contains no tasks');const byId=new Map(tasks.map(task=>[task.id,task])),day=86400000;
 for(let pass=0;pass<tasks.length;pass++){let changed=false;for(const task of tasks){if(task.start)continue;const explicit=task.fields.find(value=>/^\d{4}-\d\d-\d\d$/.test(value)),after=task.fields.find(value=>/^after\s+/i.test(value));if(explicit){task.start=Date.parse(`${explicit}T00:00:00Z`);changed=true}else if(after){const prior=byId.get(after.replace(/^after\s+/i,''));if(prior?.start){task.start=prior.end;changed=true}}if(task.start){task.duration=parseInt(task.fields.find(value=>/^\d+d$/i.test(value))||'0d',10);task.end=task.start+task.duration*day}}if(!changed)break}
 const dated=tasks.filter(task=>task.start);if(!dated.length)throw new Error('Gantt tasks need an explicit start date');const base=Math.min(...dated.map(task=>task.start));for(const task of tasks)if(!task.start){task.start=base;task.end=base;task.duration=0}const span=Math.max(1,Math.ceil((Math.max(...tasks.map(task=>task.end))-base)/day)),left=210,scale=18,top=66,row=42,sectionHeight=30,height=top+tasks.length*row+sections.length*sectionHeight+24,width=left+span*scale+40;const svg=svgNode('svg',{viewBox:`0 0 ${width} ${height}`,role:'img','aria-label':'Mermaid Gantt timeline',width,height,preserveAspectRatio:'xMinYMin meet'});svgLabel(svg,title,left,26,{anchor:'start',size:18});
 const tick=Math.max(1,Math.ceil(span/12));for(let offset=0;offset<=span;offset+=tick){const x=left+offset*scale;svg.append(svgNode('line',{x1:x,y1:top-8,x2:x,y2:height-16,stroke:'#e1e6ed'}));svgLabel(svg,new Date(base+offset*day).toISOString().slice(5,10),x,top-18,{size:10,fill:'#5e6c84'})}
 let y=top;for(const group of sections){svg.append(svgNode('rect',{x:0,y:y-18,width,height:sectionHeight,fill:'#e9f2ff'}));svgLabel(svg,group.name,12,y,{anchor:'start',size:13,fill:'#0747a6'});y+=sectionHeight;for(const task of group.tasks){const x=left+(task.start-base)/day*scale,w=Math.max(8,task.duration*scale);svgLabel(svg,task.label,12,y+4,{anchor:'start',size:12});if(task.status==='milestone')svg.append(svgNode('polygon',{points:`${x},${y-8} ${x+9},${y+1} ${x},${y+10} ${x-9},${y+1}`,fill:'#0052cc'}));else svg.append(svgNode('rect',{x,y:y-9,width:w,height:20,rx:4,fill:task.status==='done'?'#36b37e':task.status==='crit'?'#de350b':'#4c9aff'}));if(task.duration)svgLabel(svg,`${task.duration}d`,x+w+18,y+4,{anchor:'start',size:10,fill:'#5e6c84'});y+=row}}return svg
}
function renderMermaidDiagrams(container){for(const code of container.querySelectorAll('pre > code.language-mermaid')){const pre=code.parentElement,source=code.textContent.trim(),figure=node('figure',undefined,'mermaid-diagram');try{const svg=/^flowchart\b/i.test(source)?flowchartSvg(source):/^gantt\b/i.test(source)?ganttSvg(source):null;if(!svg)throw new Error('This Mermaid diagram type is not supported in the local viewer');figure.append(svg)}catch(error){figure.classList.add('diagram-error');figure.append(node('p',`${error.message}. Mermaid source is shown below.`,'hint'));figure.append(pre.cloneNode(true))}pre.replaceWith(figure)}}
async function openDocument(path){byId('docContent').replaceChildren(node('p','Loading document…','doc-empty'));try{const response=await fetch(`/api/document?path=${encodeURIComponent(path)}`);const result=await response.json();if(!response.ok)throw new Error(result.error||'Could not load document');currentDocPath=result.path;byId('docContent').replaceChildren();const heading=node('div',`${result.path} · ${result.title}`,'hint');heading.style.marginBottom='20px';byId('docContent').append(heading);const rendered=node('div');rendered.innerHTML=result.html;byId('docContent').append(rendered);renderMermaidDiagrams(rendered);renderDocumentList();byId('docContent').scrollTop=0}catch(error){byId('docContent').replaceChildren(node('p',`Could not load document: ${error.message}`,'doc-empty'))}}
byId('docContent').addEventListener('click',event=>{const link=event.target.closest('a');if(!link||!link.href.startsWith(location.origin+'/api/document?path='))return;event.preventDefault();const url=new URL(link.href);openDocument(url.searchParams.get('path'))});
function itemCategory(item){return item.category||'Unassigned / Other'}
function updateCategoryFilter(){const select=byId('category'),selected=select.value;const categories=new Set(items.map(itemCategory));if(selected)categories.add(selected);select.replaceChildren();const all=node('option','All categories');all.value='';select.append(all);for(const category of [...categories].sort((a,b)=>a.localeCompare(b))){const option=node('option',category);option.value=category;select.append(option)}select.value=selected}
function filtered(){const q=byId('search').value.toLowerCase();const p=byId('priority').value;const s=byId('status').value;const c=byId('category').value;return items.filter(x=>(!p||x.priority===p)&&(!s||x.status===s)&&(!c||itemCategory(x)===c)&&(!q||[x.testId,x.findingId,x.title,itemCategory(x),x.owner].join(' ').toLowerCase().includes(q)))}
function render(){updateCategoryFilter();const body=byId('rows');body.replaceChildren();const rows=filtered();byId('stats').textContent=`${rows.length} shown · ${items.length} total`;
 if(!rows.length){const tr=node('tr');const td=node('td','No matching remediation items.','empty');td.colSpan=6;tr.append(td);body.append(tr);return}
 const byCategory=byId('groupBy').value==='category';const priorities=['P1','P2','P3','P4'];const groups=byCategory?[...new Set(rows.map(itemCategory))].sort((a,b)=>a.localeCompare(b)):priorities;
 for(const name of groups){const group=rows.filter(x=>byCategory?itemCategory(x)===name:x.priority===name);if(!group.length)continue;if(byCategory)group.sort((a,b)=>(priorities.indexOf(a.priority)+1||priorities.length+1)-(priorities.indexOf(b.priority)+1||priorities.length+1));const heading=node('tr',undefined,'group');const cell=node('td',`${name} · ${group.length} item${group.length===1?'':'s'}`);cell.colSpan=6;heading.append(cell);body.append(heading);
  for(const item of group){const tr=node('tr',undefined,`item${item.testId===selectedId?' selected':''}`);tr.addEventListener('click',()=>showDetail(item.testId));const pcell=node('td');pcell.append(node('span',item.priority,`pill ${item.priority}`));tr.append(pcell);tr.append(node('td',item.title));tr.append(node('td',itemCategory(item)));tr.append(node('td',item.status));tr.append(node('td',item.owner||'Unassigned'));tr.append(node('td',item.targetDate));body.append(tr)}
 }
}
function showDetail(testId){selectedId=testId;const item=items.find(x=>x.testId===testId);if(!item)return;render();const pane=byId('detail');pane.replaceChildren();
 pane.append(node('h2',item.title));pane.append(node('p',`${item.findingId} · ${item.testId}`,'meta'));
 pane.append(node('p',`Category source: ${item.categorySource||'Automatic'}`,'meta'));
 const links=node('div',undefined,'links');if(item.reference){const a=node('a','Maester test');a.href=item.reference.match(/\((https?:\/\/[^)]+)\)/)?.[1]||'#';a.target='_blank';a.rel='noopener noreferrer';links.append(a)}if(item.riskId){const a=node('a',item.riskId);a.href=`Risk-Register.md#${encodeURIComponent(item.riskId)}`;links.append(a)}pane.append(links);
 const form=node('form');form.id='editForm';
 const field=(label,id,value,type='text',options)=>{const wrapper=node('label',undefined,'field');wrapper.append(node('span',label));let input;if(type==='select'){input=node('select');for(const opt of options){const o=node('option',opt);o.value=opt;input.append(o)}}else{input=node('input');input.type=type}input.id=id;input.value=value||'';wrapper.append(input);form.append(wrapper)};
 field('Category','editCategory',item.category,'select',__AREA_CATEGORIES__);
 field('Suggested priority','editPriority',item.priority,'select',['P1','P2','P3','P4']);
 field('Owner','editOwner',item.owner);
 field('Status','editStatus',item.status,'select',['Not Started','In Progress','Validation Pending','Complete','Reopened']);
 field('Target date','editDate',item.targetDate,'date');
 const ev=node('label',undefined,'field');ev.append(node('span','Validation evidence'));const textarea=node('textarea');textarea.id='editEvidence';textarea.value=item.evidence||'';textarea.placeholder='Paste an evidence folder or file link, plus a short note if useful.';ev.append(textarea);ev.append(node('small','The evidence folder is under this tenant’s Evidence directory. Uploads are limited to 8 MB.','hint'));form.append(ev);
 const uploadField=node('label',undefined,'field');uploadField.append(node('span','Upload evidence file'));const fileInput=node('input');fileInput.type='file';fileInput.id='evidenceFile';uploadField.append(fileInput);form.append(uploadField);
 const button=node('button','Save changes');button.type='submit';form.append(button);const uploadButton=node('button','Upload evidence');uploadButton.type='button';uploadButton.style.marginLeft='8px';form.append(uploadButton);pane.append(form);const message=node('div');message.id='message';pane.append(message);
 uploadButton.addEventListener('click',async()=>{const file=fileInput.files[0];if(!file){message.textContent='Choose a file to upload.';return}uploadButton.disabled=true;message.textContent='Uploading…';try{const data=new FormData();data.append('file',file);const response=await fetch(`/api/evidence?testId=${encodeURIComponent(testId)}&tenantKey=${encodeURIComponent(currentTenantKey)}`,{method:'POST',body:data});if(!response.ok){const result=await response.json();throw new Error(result.error||'Upload failed')}items=await response.json();render();showDetail(testId);byId('message').textContent=`Uploaded ${file.name} and added its evidence link.`}catch(error){message.textContent=error.message}finally{uploadButton.disabled=false}});
 form.addEventListener('submit',async event=>{event.preventDefault();button.disabled=true;message.textContent='Saving…';try{const response=await fetch('/api/update',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({testId,tenantKey:currentTenantKey,category:byId('editCategory').value,priority:byId('editPriority').value,owner:byId('editOwner').value,status:byId('editStatus').value,targetDate:byId('editDate').value,evidence:byId('editEvidence').value})});if(!response.ok)throw new Error(await response.text());items=await response.json();render();showDetail(testId);byId('message').textContent='Saved to Remediation-Tracker.md'}catch(error){message.textContent=error.message}finally{button.disabled=false}});
}
function daysUntilReview(value){if(!value)return null;const today=new Date();today.setHours(0,0,0,0);return Math.floor((new Date(`${value}T00:00:00`)-today)/86400000)}
function filteredRisks(){const query=byId('riskSearch').value.toLowerCase();const status=byId('riskStatus').value;const review=byId('riskReviewFilter').value;return riskItems.filter(item=>{const days=daysUntilReview(item.reviewDate);const active=!['Closed','Not a Risk'].includes(item.status);return(!status||item.status===status)&&(!query||[item.riskId,item.testId,item.finding,item.riskStatement,item.category,item.owner,item.consolidatedUnder].join(' ').toLowerCase().includes(query))&&(!review||(review==='overdue'?active&&days!==null&&days<0:active&&days!==null&&days>=0&&days<=30))})}
function renderRiskItems(){const body=byId('riskRows');body.replaceChildren();const rows=filteredRisks();const active=riskItems.filter(item=>!['Closed','Not a Risk'].includes(item.status));const overdue=active.filter(item=>{const days=daysUntilReview(item.reviewDate);return days!==null&&days<0}).length;byId('riskStats').textContent=`${rows.length} shown · ${riskItems.length} total · ${riskItems.filter(item=>item.status==='Needs Assessment').length} awaiting assessment · ${overdue} overdue reviews`;if(!rows.length){const tr=node('tr');const td=node('td','No matching risks.','empty');td.colSpan=7;tr.append(td);body.append(tr);return}for(const item of rows){const tr=node('tr',undefined,`item${item.riskId===selectedRiskId?' selected':''}`);tr.addEventListener('click',()=>showRiskDetail(item.riskId));tr.append(node('td',item.riskId));tr.append(node('td',item.riskStatement||item.finding||'Manually identified risk'));tr.append(node('td',item.inherentRating?`${item.inherentRating} (${item.inherentScore})`:'Not assessed'));tr.append(node('td',item.status));tr.append(node('td',item.approvedPriority||'—'));tr.append(node('td',item.owner||'Unassigned'));tr.append(node('td',item.reviewDate||'—'));body.append(tr)}}
function riskField(form,label,key,value,type='text',options=[]){const wrapper=node('label',undefined,'field');wrapper.append(node('span',label));let input;if(type==='select'){input=node('select');const blank=node('option','Select…');blank.value='';input.append(blank);for(const option of options){const item=node('option',option);item.value=option;input.append(item)}}else if(type==='textarea'){input=node('textarea')}else{input=node('input');input.type=type}input.id=`risk-${key}`;input.value=value||'';wrapper.append(input);form.append(wrapper)}
function showRiskDetail(riskId){
 const item=riskItems.find(value=>value.riskId===riskId);if(!item)return;
 selectedRiskId=riskId;renderRiskItems();
 const pane=byId('riskDetail');pane.replaceChildren(node('h2',item.riskId));
 pane.append(node('p',item.testId?`${item.testId} · ${item.finding}`:item.finding,'meta'));
 pane.append(node('p',`Category source: ${item.categorySource} · Latest Maester result: ${item.latestResult||'Not applicable'}`,'meta'));
 pane.append(node('p',`Confidence: ${item.assessmentConfidence||'not assessed'} · Inherent: ${item.inherentScore?`${item.inherentRating} (${item.inherentScore})`:'not assessed'} · Residual: ${item.residualScore?`${item.residualRating} (${item.residualScore})`:'not assessed'}`,'meta'));
 if(item.latestResult==='Passed'&&item.status!=='Closed')pane.append(node('p','Maester observed a pass. Review evidence and residual risk before closing.','hint'));
 if(item.reference){const link=node('a','Maester test reference');link.href=item.reference.match(/\((https?:\/\/[^)]+)\)/)?.[1]||'#';link.target='_blank';link.rel='noopener noreferrer';pane.append(link)}
 const related=riskItems.filter(value=>value.consolidatedUnder===riskId).map(value=>value.testId||value.riskId);
 if(related.length)pane.append(node('p',`Consolidated findings: ${related.join(', ')}`,'hint'));
 if(item.consolidatedUnder)pane.append(node('p',`Consolidated under: ${item.consolidatedUnder}`,'hint'));
 const form=node('form');form.id='riskEditForm';form.append(node('h3','Risk assessment'));
 riskField(form,'Risk statement (cause, event, impact)','riskStatement',item.riskStatement,'textarea');
 riskField(form,'Affected service or scope','affectedScope',item.affectedScope,'textarea');
 riskField(form,'Assessment confidence','assessmentConfidence',item.assessmentConfidence,'select',__CONFIDENCE_LEVELS__);
 riskField(form,'Category','category',item.category,'select',__AREA_CATEGORIES__);
 riskField(form,'Inherent impact','inherentImpact',item.inherentImpact,'select',__IMPACTS__);
 riskField(form,'Inherent likelihood','inherentLikelihood',item.inherentLikelihood,'select',__LIKELIHOODS__);
 riskField(form,'Existing / compensating controls','existingControls',item.existingControls,'textarea');
 riskField(form,'Residual impact','residualImpact',item.residualImpact,'select',__IMPACTS__);
 riskField(form,'Residual likelihood','residualLikelihood',item.residualLikelihood,'select',__LIKELIHOODS__);
 riskField(form,'Consolidate under assessed risk ID','consolidatedUnder',item.consolidatedUnder,'select',riskItems.filter(value=>value.riskId!==riskId&&!['Needs Assessment','Not a Risk','Closed'].includes(value.status)).map(value=>value.riskId));
 form.append(node('h3','Treatment and ownership'));
 riskField(form,'Treatment response','treatmentResponse',item.treatmentResponse,'select',__TREATMENT_RESPONSES__);
 riskField(form,'Treatment plan','treatmentPlan',item.treatmentPlan,'textarea');
 riskField(form,'Accountable owner','owner',item.owner);
 riskField(form,'Target date','targetDate',item.targetDate,'date');
 riskField(form,'Approved remediation priority','approvedPriority',item.approvedPriority,'select',__RISK_PRIORITIES__);
 riskField(form,'Risk status','status',item.status,'select',__RISK_STATUSES__);
 riskField(form,'Next review date','reviewDate',item.reviewDate,'date');
 form.append(node('h3','Acceptance and evidence'));
 riskField(form,'Accepted by','acceptedBy',item.acceptedBy);
 riskField(form,'Acceptance date','acceptanceDate',item.acceptanceDate,'date');
 riskField(form,'Acceptance rationale','acceptanceRationale',item.acceptanceRationale,'textarea');
 riskField(form,'Decision notes','decisionNotes',item.decisionNotes,'textarea');
 riskField(form,'Evidence / validation','evidence',item.evidence,'textarea');
 riskField(form,'Evidence date','evidenceDate',item.evidenceDate,'date');
 riskField(form,'Linked remediation ID','remediationId',item.remediationId);
 const button=node('button','Save risk');button.type='submit';form.append(button);pane.append(form);
 const message=node('div');message.id='riskMessage';pane.append(message);
 form.addEventListener('submit',async event=>{
  event.preventDefault();button.disabled=true;message.textContent='Saving…';
  const fields=['category','riskStatement','affectedScope','assessmentConfidence','inherentImpact','inherentLikelihood','existingControls','residualImpact','residualLikelihood','consolidatedUnder','treatmentResponse','treatmentPlan','owner','targetDate','approvedPriority','status','reviewDate','acceptedBy','acceptanceDate','acceptanceRationale','decisionNotes','evidence','evidenceDate','remediationId'];
  const changes=Object.fromEntries(fields.map(key=>[key,byId(`risk-${key}`).value]));
  try{
   const response=await fetch('/api/risk-update',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({tenantKey:currentTenantKey,riskId,changes})});
   const result=await response.json();if(!response.ok)throw new Error(result.error||'Could not save risk');
   riskItems=result;renderRiskItems();showRiskDetail(riskId);byId('riskMessage').textContent='Saved to the tenant risk register.';
  }catch(error){message.textContent=error.message}finally{button.disabled=false}
 });
}
async function addRisk(){const button=byId('addRisk');button.disabled=true;byId('riskStats').textContent='Adding risk…';const existingIds=new Set(riskItems.map(item=>item.riskId));try{const response=await fetch('/api/risk-create',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({tenantKey:currentTenantKey})});const result=await response.json();if(!response.ok)throw new Error(result.error||'Could not add risk');riskItems=result;const created=riskItems.find(item=>!existingIds.has(item.riskId));renderRiskItems();if(created)showRiskDetail(created.riskId)}catch(error){byId('riskStats').textContent=`Could not add risk: ${error.message}`}finally{button.disabled=false}}
for(const id of ['search','priority','status','category','groupBy'])byId(id).addEventListener('input',render);
for(const id of ['riskSearch','riskStatus','riskReviewFilter'])byId(id).addEventListener('input',renderRiskItems);
byId('addRisk').addEventListener('click',addRisk);
byId('discoveryDocument').addEventListener('change',event=>{currentDiscoveryName=event.target.value;loadDiscoveryDocument(currentDiscoveryName).catch(error=>{byId('discoveryMessage').textContent=`Could not load discovery document: ${error.message}`})});
byId('reloadDiscovery').addEventListener('click',reloadDiscoveryDocument);
byId('saveDiscovery').addEventListener('click',saveDiscoveryDocument);
for(const tab of document.querySelectorAll('.view-tab'))tab.addEventListener('click',()=>setView(tab.dataset.view));
for(const tab of document.querySelectorAll('.tenant-view-tab'))tab.addEventListener('click',()=>setTenantView(tab.dataset.tenantView));
byId('tenantSelect').addEventListener('change',event=>selectTenant(event.target.value));
byId('docSearch').addEventListener('input',renderDocumentList);
load().catch(error=>{byId('stats').textContent=`Could not load tracker: ${error.message}`});
</script>
</body>
</html>"""


class DashboardServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def make_handler(tracker: Path, expected_port: int):
    class Handler(BaseHTTPRequestHandler):
        server_version = "RemediationDashboard/1.0"

        def request_tracker(self, tenant_key: str | None) -> Path:
            tenants_root = tracker.parent.parent.parent
            return resolve_tenant_tracker(tenant_key or tracker.parent.parent.name, tenants_root)

        def send_body(self, status: int, content_type: str, body: bytes):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; style-src 'unsafe-inline'; "
                "script-src 'unsafe-inline'; connect-src 'self'; "
                "frame-ancestors 'none'; base-uri 'none'",
            )
            self.end_headers()
            self.wfile.write(body)

        def send_json(self, status: int, value):
            body = json.dumps(value, ensure_ascii=False).encode("utf-8")
            self.send_body(status, "application/json; charset=utf-8", body)

        def do_GET(self):
            request = urlparse(self.path)
            route = request.path
            if route == "/":
                replacements = {
                    "__AREA_CATEGORIES__": json.dumps(AREA_CATEGORIES),
                    "__IMPACTS__": json.dumps(IMPACTS),
                    "__LIKELIHOODS__": json.dumps(LIKELIHOODS),
                    "__CONFIDENCE_LEVELS__": json.dumps(CONFIDENCE_LEVELS),
                    "__TREATMENT_RESPONSES__": json.dumps(TREATMENT_RESPONSES),
                    "__RISK_PRIORITIES__": json.dumps(RISK_PRIORITIES),
                    "__RISK_STATUSES__": json.dumps(RISK_STATUSES),
                    "__RISK_STATUS_OPTIONS__": "".join(
                        f'<option value="{html.escape(status, quote=True)}">'
                        f"{html.escape(status)}</option>"
                        for status in RISK_STATUSES
                    ),
                }
                page = HTML
                for placeholder, value in replacements.items():
                    page = page.replace(placeholder, value)
                self.send_body(200, "text/html; charset=utf-8", page.encode("utf-8"))
                return
            if route == "/api/tenants":
                tenants = available_tenants(tracker.parent.parent.parent)
                self.send_json(200, {
                    "tenants": [{"key": key} for key, _ in tenants],
                    "selected": tracker.parent.parent.name,
                })
                return
            if route == "/api/items":
                try:
                    tenant_key = parse_qs(request.query).get("tenantKey", [None])[0]
                    selected_tracker = self.request_tracker(tenant_key)
                    with LOCK:
                        _, _, items = load_tracker(selected_tracker)
                    self.send_json(200, items)
                except (OSError, ValueError) as error:
                    self.send_json(400, {"error": str(error)})
                return
            if route == "/api/risk-items":
                try:
                    tenant_key = parse_qs(request.query).get("tenantKey", [None])[0]
                    risk_path = resolve_tenant_document(
                        tenant_key or tracker.parent.parent.name,
                        "risk",
                        tracker.parent.parent.parent,
                    )
                    with LOCK:
                        risk_items = load_risk_items(risk_path)
                    self.send_json(200, risk_items)
                except (OSError, ValueError) as error:
                    self.send_json(400, {"error": str(error)})
                return
            if route == "/api/discovery-documents":
                try:
                    tenant_key = parse_qs(request.query).get("tenantKey", [None])[0]
                    directory = resolve_tenant_discovery_directory(
                        tenant_key or tracker.parent.parent.name,
                        tracker.parent.parent.parent,
                    )
                    documents = []
                    for path in sorted(directory.glob("*.md")):
                        title = next(
                            (
                                line.lstrip("#").strip()
                                for line in path.read_text(encoding="utf-8").splitlines()
                                if line.startswith("#")
                            ),
                            path.stem.replace("-", " "),
                        )
                        documents.append({"name": path.name, "title": title})
                    self.send_json(200, {"documents": documents})
                except (OSError, ValueError) as error:
                    self.send_json(400, {"error": str(error)})
                return
            if route == "/api/discovery-document":
                try:
                    query = parse_qs(request.query)
                    tenant_key = query.get("tenantKey", [tracker.parent.parent.name])[0]
                    name = query.get("name", [""])[0]
                    path = resolve_tenant_discovery_document(
                        tenant_key,
                        name,
                        tracker.parent.parent.parent,
                    )
                    content = path.read_text(encoding="utf-8")
                    title = next(
                        (
                            line.lstrip("#").strip()
                            for line in content.splitlines()
                            if line.startswith("#")
                        ),
                        path.stem.replace("-", " "),
                    )
                    self.send_json(200, {
                        "name": path.name,
                        "title": title,
                        "content": content,
                        "html": render_markdown(content, path),
                    })
                except (OSError, ValueError) as error:
                    self.send_json(400, {"error": str(error)})
                return
            if route == "/api/tenant-document":
                try:
                    query = parse_qs(request.query)
                    tenant_key = query.get("tenantKey", [tracker.parent.parent.name])[0]
                    view = query.get("view", [""])[0]
                    path = resolve_tenant_document(
                        tenant_key,
                        view,
                        tracker.parent.parent.parent,
                    )
                    content = path.read_text(encoding="utf-8")
                    title = next(
                        (
                            line.lstrip("#").strip()
                            for line in content.splitlines()
                            if line.startswith("#")
                        ),
                        path.stem.replace("-", " "),
                    )
                    self.send_json(200, {
                        "title": title,
                        "html": render_markdown(content, path),
                    })
                except (OSError, ValueError) as error:
                    self.send_json(400, {"error": str(error)})
                return
            if route == "/api/docs":
                try:
                    area = parse_qs(request.query).get("area", [""])[0]
                    self.send_json(200, list_documents(area))
                except (OSError, ValueError) as error:
                    self.send_json(400, {"error": str(error)})
                return
            if route == "/api/document":
                try:
                    document_path = parse_qs(request.query).get("path", [""])[0]
                    path = resolve_document(document_path)
                    content = path.read_text(encoding="utf-8")
                    title = next(
                        (
                            line.lstrip("#").strip()
                            for line in content.splitlines()
                            if line.startswith("#")
                        ),
                        path.stem.replace("-", " "),
                    )
                    self.send_json(200, {
                        "path": path.relative_to(ROOT).as_posix(),
                        "title": title,
                        "html": render_markdown(content, path),
                    })
                except (OSError, ValueError) as error:
                    self.send_json(400, {"error": str(error)})
                return
            self.send_json(404, {"error": "Not found"})

        def do_POST(self):
            route = urlparse(self.path)
            if route.path not in {
                "/api/update",
                "/api/evidence",
                "/api/risk-update",
                "/api/risk-create",
                "/api/discovery-update",
            }:
                self.send_json(404, {"error": "Not found"})
                return
            host = self.headers.get("Host", "")
            origin = self.headers.get("Origin", "")
            if host not in {f"127.0.0.1:{expected_port}", f"localhost:{expected_port}"}:
                self.send_json(403, {"error": "Unexpected host"})
                return
            if origin not in {
                f"http://127.0.0.1:{expected_port}",
                f"http://localhost:{expected_port}",
            }:
                self.send_json(403, {"error": "Unexpected request origin"})
                return
            try:
                if route.path == "/api/evidence":
                    self.handle_evidence_upload(route)
                    return
                length = int(self.headers.get("Content-Length", "0"))
                maximum_json_size = (
                    MAX_DISCOVERY_REQUEST_BYTES
                    if route.path == "/api/discovery-update"
                    else MAX_JSON_REQUEST_BYTES
                )
                if length <= 0 or length > maximum_json_size:
                    raise ValueError("Invalid request size")
                payload = json.loads(self.rfile.read(length))
                if not isinstance(payload, dict):
                    raise ValueError("Invalid update payload")
                if route.path == "/api/discovery-update":
                    tenant_key = payload.get("tenantKey") or tracker.parent.parent.name
                    name = payload.get("name")
                    content = payload.get("content")
                    if not isinstance(name, str) or not isinstance(content, str):
                        raise ValueError("Invalid discovery document payload")
                    path = save_discovery_document(
                        tenant_key,
                        name,
                        content,
                        tracker.parent.parent.parent,
                    )
                    saved_content = path.read_text(encoding="utf-8")
                    title = next(
                        (
                            line.lstrip("#").strip()
                            for line in saved_content.splitlines()
                            if line.startswith("#")
                        ),
                        path.stem.replace("-", " "),
                    )
                    self.send_json(200, {
                        "name": path.name,
                        "title": title,
                        "html": render_markdown(saved_content, path),
                    })
                    return
                if route.path == "/api/risk-update":
                    risk_id = payload.get("riskId")
                    changes = payload.get("changes")
                    if not isinstance(risk_id, str) or not isinstance(changes, dict):
                        raise ValueError("Invalid risk update payload")
                    risk_path = resolve_tenant_document(
                        payload.get("tenantKey") or tracker.parent.parent.name,
                        "risk",
                        tracker.parent.parent.parent,
                    )
                    risk_items = save_risk_item(risk_path, risk_id, changes)
                    self.send_json(200, risk_items)
                    return
                if route.path == "/api/risk-create":
                    risk_path = resolve_tenant_document(
                        payload.get("tenantKey") or tracker.parent.parent.name,
                        "risk",
                        tracker.parent.parent.parent,
                    )
                    risk_items = create_risk_item(risk_path)
                    self.send_json(200, risk_items)
                    return
                if not isinstance(payload.get("testId"), str):
                    raise ValueError("Invalid update payload")
                selected_tracker = self.request_tracker(payload.get("tenantKey"))
                items = save_item(selected_tracker, payload["testId"], payload)
                self.send_json(200, items)
            except (OSError, ValueError, KeyError, json.JSONDecodeError) as error:
                self.send_json(400, {"error": str(error)})

        def handle_evidence_upload(self, route):
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > MAX_REQUEST_BYTES:
                raise ValueError("Evidence files must be 8 MB or smaller")
            content_type = self.headers.get("Content-Type", "")
            if not content_type.lower().startswith("multipart/form-data;"):
                raise ValueError("Upload must use multipart form data")

            try:
                content_type_bytes = content_type.encode("ascii")
            except UnicodeEncodeError as error:
                raise ValueError("Invalid multipart content type") from error
            message = BytesParser(policy=policy.default).parsebytes(
                b"MIME-Version: 1.0\r\nContent-Type: "
                + content_type_bytes
                + b"\r\n\r\n"
                + self.rfile.read(length)
            )
            if not message.is_multipart():
                raise ValueError("Invalid multipart upload")
            files = [
                part
                for part in message.iter_parts()
                if part.get_param("name", header="content-disposition") == "file"
                and part.get_filename()
            ]
            if len(files) != 1:
                raise ValueError("Upload exactly one evidence file")

            payload = files[0].get_payload(decode=True) or b""
            if len(payload) > MAX_UPLOAD_BYTES:
                raise ValueError("Evidence files must be 8 MB or smaller")
            test_id = parse_qs(route.query).get("testId", [""])[0]
            tenant_key = parse_qs(route.query).get("tenantKey", [None])[0]
            selected_tracker = self.request_tracker(tenant_key)
            items = save_evidence(selected_tracker, test_id, files[0].get_filename(), payload)
            self.send_json(200, items)

        def log_message(self, format_string, *args):
            print(f"{self.address_string()} - {format_string % args}")

    return Handler


def main() -> int:
    args = parse_args()
    if not 1024 <= args.port <= 65535:
        print("Port must be between 1024 and 65535", file=sys.stderr)
        return 2
    try:
        tracker = resolve_tracker(args.tenant_key)
        server = DashboardServer(
            ("127.0.0.1", args.port),
            make_handler(tracker, args.port),
        )
    except (OSError, ValueError) as error:
        print(f"Could not start dashboard: {error}", file=sys.stderr)
        return 1

    print(f"Editing: {tracker}")
    print(f"Open http://127.0.0.1:{args.port} in your browser. Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping remediation dashboard.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
