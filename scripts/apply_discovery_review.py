#!/usr/bin/env python3
"""Apply an explicitly approved discovery review to the managed assessment section."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
START = "<!-- DISCOVERY-REVIEW:START -->"
END = "<!-- DISCOVERY-REVIEW:END -->"


def _safe_cell(value: object) -> str:
    text = json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else str(value)
    return (
        text.replace("\r", " ")
        .replace("\n", " ")
        .replace("\\", "\\\\")
        .replace("|", r"\|")
        .replace("[", r"\[")
        .replace("]", r"\]")
        .replace("`", "&#96;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _render_block(review: dict) -> str:
    tenant_id = review.get("TenantId")
    tenant_key = review.get("TenantKey")
    captured = review.get("CollectedAtUtc")
    if not isinstance(tenant_id, str) or not re.fullmatch(
        r"[0-9a-fA-F]{8}-([0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}", tenant_id
    ):
        raise ValueError("Invalid TenantId in assessment refresh.")
    if not isinstance(tenant_key, str) or not re.fullmatch(r"[A-Za-z0-9.-]+", tenant_key):
        raise ValueError("Invalid TenantKey in assessment refresh.")
    if not isinstance(captured, str) or not captured:
        raise ValueError("Invalid CollectedAtUtc in assessment refresh.")
    observations = review.get("Observations")
    gaps = review.get("PotentialGapsToValidate")
    limitations = review.get("DataLimitations")
    if not all(isinstance(value, list) for value in (observations, gaps, limitations)):
        raise ValueError("Incomplete assessment refresh content.")
    if any(not isinstance(item, dict) for item in limitations):
        raise ValueError("Invalid data limitation in assessment refresh.")

    lines = [
        "### Discovery Evidence Review",
        "",
        f"- **Tenant:** `{_safe_cell(tenant_key)}` (`{_safe_cell(tenant_id)}`)",
        f"- **Captured:** {_safe_cell(captured)}",
        "- **Status:** Assessor review required; no gap status or priority assigned.",
        "",
        "| Area | Observed state | Collection status | Evidence |",
        "|------|----------------|-------------------|----------|",
    ]
    for item in observations:
        if not isinstance(item, dict):
            raise ValueError("Invalid observation in assessment refresh.")
        observed = "Not collected"
        if item.get("Status") == "Available":
            observed = item.get("Summary")
            if not isinstance(observed, str):
                value = item.get("ObservedValue")
                if isinstance(value, dict):
                    observed = "; ".join(
                        f"{key}: {value[key]}" for key in value if value[key] is not None
                    )
                else:
                    observed = str(value) if value is not None else "No aggregate details reported"
        lines.append(
            f"| {_safe_cell(item.get('Area', 'Unknown'))} | "
            f"{_safe_cell(observed)} | {_safe_cell(item.get('Status', 'Unknown'))} | "
            f"{_safe_cell(item.get('Evidence', ''))} |"
        )
    lines.extend(["", "#### Potential Gaps to Validate", ""])
    if gaps:
        lines.extend(
            [
                "| Area | Observation | Review prompt | Evidence |",
                "|------|-------------|---------------|----------|",
            ]
        )
        for item in gaps:
            if not isinstance(item, dict):
                raise ValueError("Invalid potential gap in assessment refresh.")
            lines.append(
                f"| {_safe_cell(item.get('Area', 'Unknown'))} | "
                f"{_safe_cell(item.get('Observation', ''))} | "
                f"{_safe_cell(item.get('ReviewPrompt', ''))} | "
                f"{_safe_cell(item.get('Evidence', ''))} |"
            )
    else:
        lines.append("No rule-based review prompts were triggered by the available aggregate counts.")
    if limitations:
        lines.extend(["", "#### Collection Limitations", ""])
        lines.extend(
            f"- {_safe_cell(item.get('Source', 'Unknown'))}: {_safe_cell(item.get('Status', 'Unknown'))}"
            for item in limitations
            if isinstance(item, dict)
        )
    lines.extend(
        [
            "",
            "> Discovery inventory is evidence for assessor review, not a compliance determination. Validate applicability, control effectiveness, exceptions, and business context before recording a gap or priority.",
        ]
    )
    return "\n".join(lines)


def apply_review(
    review_path: Path,
    project_root: Path,
    apply: bool,
    tenants_root: Path | None = None,
) -> Path | None:
    review = json.loads(review_path.read_text(encoding="utf-8"))
    if not isinstance(review, dict) or review.get("SchemaVersion") != 1:
        raise ValueError("Unsupported assessment refresh schema.")
    block = _render_block(review)
    tenant_key = review["TenantKey"]
    if not apply:
        print("Review-only: no files changed. Re-run with --apply after approving the draft.")
        print(block)
        return None

    tenant_workspace_root = tenants_root or project_root / "Brownfield" / "Tenants"
    target = tenant_workspace_root / tenant_key / "Assessments" / "Current-State-vs-Target-State.md"
    template = project_root / "Brownfield" / "Current-State-vs-Target-State.md"
    source = target if target.is_file() else template
    original = source.read_text(encoding="utf-8")
    if original.count(START) == 0 and original.count(END) == 0:
        heading = re.search(r"(?m)^## Current State\s*$", original)
        if not heading:
            raise ValueError(f"Could not find the executive-summary Current State section in {source}.")
        managed_placeholder = (
            f"\n{START}\n_Discovery evidence review has not been applied._\n{END}\n"
        )
        original = original[: heading.end()] + managed_placeholder + original[heading.end() :]
    if original.count(START) != 1 or original.count(END) != 1:
        raise ValueError(f"Expected exactly one managed discovery review block in {target}.")
    start = original.index(START) + len(START)
    end = original.index(END)
    if end < start:
        raise ValueError(f"Discovery review markers are out of order in {target}.")
    updated = original[:start] + "\n" + block + "\n" + original[end:]

    backup_dir = review_path.parent / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup = backup_dir / target.name
    index = 1
    while backup.exists():
        backup = backup_dir / f"{target.stem}-{index}{target.suffix}"
        index += 1
    shutil.copy2(source, backup)

    temp_path: Path | None = None
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=target.parent, prefix=f".{target.name}.", delete=False
        ) as handle:
            handle.write(updated)
            temp_path = Path(handle.name)
        os.replace(temp_path, target)
    except OSError:
        if temp_path and temp_path.exists():
            temp_path.unlink()
        raise
    print(f"Applied discovery review to {target}. Backup: {backup}")
    return backup


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Review or explicitly apply aggregate discovery observations."
    )
    parser.add_argument("review_json", type=Path, help="Path to assessment-refresh.json")
    parser.add_argument(
        "--project-root", type=Path, default=ROOT, help=argparse.SUPPRESS
    )
    parser.add_argument(
        "--tenant-root",
        type=Path,
        help="Tenant workspace root when it is outside the project default.",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help=        "Apply the reviewed block to the tenant assessment and create a backup.",
    )
    args = parser.parse_args(argv)
    try:
        apply_review(
            args.review_json.expanduser().resolve(),
            args.project_root.resolve(),
            args.apply,
            args.tenant_root.expanduser().resolve() if args.tenant_root else None,
        )
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"Discovery review apply failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
