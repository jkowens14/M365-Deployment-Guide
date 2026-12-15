"""Keep the assessment's priority totals synchronized with its remediation tracker."""

from collections.abc import Iterable
from pathlib import Path

PRIORITIES = ("P1", "P2", "P3", "P4")
CORE_AREAS = ("Identity", "Endpoint Management", "Security", "Collaboration")
MANUAL_AREAS = ("Azure", "Licensing", "Operations")
AREA_CATEGORIES = (*CORE_AREAS, *MANUAL_AREAS, "Unassigned / Other")
START = "<!-- REMEDIATION-PRIORITY-SUMMARY:START -->"
END = "<!-- REMEDIATION-PRIORITY-SUMMARY:END -->"


def priority_summary_block(
    items: Iterable[tuple[str, str, str]]
) -> str:
    area_counts = {
        area: {"Open": 0, "Closed": 0}
        for area in AREA_CATEGORIES
    }
    priority_counts = {
        priority: {"Open": 0, "Closed": 0}
        for priority in (*PRIORITIES, "Unassigned / Other")
    }
    for area, priority, status in items:
        area = area if area in AREA_CATEGORIES else "Unassigned / Other"
        priority = priority if priority in PRIORITIES else "Unassigned / Other"
        state = "Closed" if status in {"Complete", "Closed"} else "Open"
        area_counts[area][state] += 1
        priority_counts[priority][state] += 1

    def totals(counts: dict[str, dict[str, int]]) -> dict[str, int]:
        return {
            state: sum(category[state] for category in counts.values())
            for state in ("Open", "Closed")
        }

    area_totals = totals(area_counts)
    priority_totals = totals(priority_counts)
    displayed_areas = (
        *CORE_AREAS,
        *(
            area
            for area in MANUAL_AREAS
            if any(area_counts[area].values())
        ),
        "Unassigned / Other",
    )

    lines = [
        START,
        "## Remediation Summary",
        "",
        "### By area",
        "",
        "| Area | Open | Closed | Total |",
        "|---|---:|---:|---:|",
        *(
            f"| {area} | {area_counts[area]['Open']} | "
            f"{area_counts[area]['Closed']} | "
            f"{sum(area_counts[area].values())} |"
            for area in displayed_areas
        ),
        f"| All tracker items | {area_totals['Open']} | "
        f"{area_totals['Closed']} | {sum(area_totals.values())} |",
        "",
        "### By priority",
        "",
        "| Priority | Open | Closed | Total |",
        "|---|---:|---:|---:|",
        *(
            f"| {priority} | {priority_counts[priority]['Open']} | "
            f"{priority_counts[priority]['Closed']} | "
            f"{sum(priority_counts[priority].values())} |"
            for priority in (*PRIORITIES, "Unassigned / Other")
        ),
        f"| All tracker items | {priority_totals['Open']} | "
        f"{priority_totals['Closed']} | {sum(priority_totals.values())} |",
        "",
        "Complete and Closed statuses count as closed; all other statuses—including Validation Pending—count as open until an owner confirms closure. Items with an ambiguous or unmatched area are grouped under Unassigned / Other; Azure, Licensing, and Operations categories can be assigned manually. Suggested priorities are not an independent risk score. See [the remediation tracker](Remediation-Tracker.md).",
        END,
    ]
    return "\n".join(lines)


def update_priority_summary(
    assessment_path: Path, items: Iterable[tuple[str, str, str]]
) -> None:
    if not assessment_path.exists():
        return

    content = assessment_path.read_text(encoding="utf-8")
    block = priority_summary_block(items)
    has_start = START in content
    has_end = END in content
    if has_start != has_end:
        raise ValueError(f"Incomplete remediation priority markers in {assessment_path}")

    if has_start:
        start = content.index(START)
        end = content.index(END, start) + len(END)
        content = (
            content[:start].rstrip("\n")
            + "\n\n"
            + block
            + "\n\n"
            + content[end:].lstrip("\n")
        )
    else:
        gap_matrix = content.find("# Gap Matrix")
        if gap_matrix < 0:
            raise ValueError(f"Gap Matrix heading not found in {assessment_path}")
        separator = content.find("\n---", gap_matrix)
        if separator < 0:
            raise ValueError(f"Gap Matrix section boundary not found in {assessment_path}")
        content = (
            content[:separator]
            + "\n\n"
            + block
            + "\n\n"
            + content[separator:].lstrip("\n")
        )

    assessment_path.write_text(content.rstrip() + "\n", encoding="utf-8")
