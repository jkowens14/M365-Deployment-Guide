#!/usr/bin/env python3
"""Populate tenant discovery worksheets from a standalone discovery snapshot."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from apply_discovery_review import apply_review
from discovery_assessment import update_discovery_documents, validate_discovery_snapshot
from discovery_reports import generate_discovery_reports

ROOT = Path(__file__).resolve().parents[1]


def safe_tenant_key(value: str) -> str:
    if re.search(r"[/\\]", value):
        raise ValueError("Tenant key must not contain path separators")
    key = re.sub(r"[^A-Za-z0-9.-]+", "-", value).strip(".-").lower()
    if not key or key in {".", ".."}:
        raise ValueError(f"Cannot use {value!r} as a tenant folder key")
    return key


def safe_evidence_link(value: str | None) -> str | None:
    if value is None:
        return None
    path = Path(value)
    if (
        path.is_absolute()
        or ".." in path.parts
        or not re.fullmatch(r"[A-Za-z0-9._/-]+", value)
    ):
        raise ValueError("Evidence link must be a safe path relative to the Discovery folder")
    return value.replace("\\", "/")


def load_snapshot(path: Path) -> dict:
    with path.open(encoding="utf-8") as handle:
        snapshot = json.load(handle)
    if not isinstance(snapshot, dict) or snapshot.get("SchemaVersion") != 1:
        raise ValueError(f"Invalid discovery snapshot: {path}")
    if not isinstance(snapshot.get("TenantId"), str) or not snapshot["TenantId"]:
        raise ValueError(f"Invalid discovery TenantId: {path}")
    if not isinstance(snapshot.get("GeneratedAtUtc"), str) or not snapshot["GeneratedAtUtc"]:
        raise ValueError(f"Invalid discovery GeneratedAtUtc: {path}")
    user_count = snapshot.get("UserCount")
    if user_count is not None and (
        isinstance(user_count, bool) or not isinstance(user_count, int) or user_count < 0
    ):
        raise ValueError(f"Invalid discovery UserCount: {path}")
    discovery = snapshot.get("Discovery")
    validate_discovery_snapshot(discovery, path)
    if discovery["TenantId"] != snapshot["TenantId"]:
        raise ValueError(f"Tenant ID mismatch between snapshot and discovery: {path}")
    license_counts = ("LicensedUserCount", "UnlicensedUserCount")
    for field in license_counts:
        value = snapshot.get(field)
        if field in snapshot and (
            isinstance(value, bool) or not isinstance(value, int) or value < 0
        ):
            raise ValueError(f"Invalid discovery {field}: {path}")
    if any(field in snapshot for field in license_counts):
        if not all(field in snapshot for field in license_counts):
            raise ValueError(f"Incomplete discovery license counts: {path}")
        if sum(snapshot[field] for field in license_counts) != snapshot.get("UserCount"):
            raise ValueError(f"Inconsistent discovery license counts: {path}")
    user_type_counts = snapshot.get("UserTypeStatusCounts")
    if user_type_counts is not None:
        if not isinstance(user_type_counts, list) or any(
            not isinstance(item, dict)
            or not isinstance(item.get("UserType"), str)
            or not isinstance(item.get("AccountEnabled"), str)
            or isinstance(item.get("Count"), bool)
            or not isinstance(item.get("Count"), int)
            or item["Count"] < 0
            for item in user_type_counts
        ):
            raise ValueError(f"Invalid discovery user status counts: {path}")
        if user_count is not None and sum(item["Count"] for item in user_type_counts) != user_count:
            raise ValueError(f"Inconsistent discovery user status counts: {path}")
    return snapshot


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Populate tenant-specific discovery documents from a discovery snapshot."
    )
    parser.add_argument("snapshot", help="Path to tenant-snapshot.json")
    parser.add_argument("--tenant-key", required=True, help="Tenant workspace key")
    parser.add_argument(
        "--evidence-link",
        help="Markdown-relative path to the collection summary from the Discovery folder",
    )
    parser.add_argument(
        "--tenant-root",
        type=Path,
        help="Tenant workspace root (defaults to <project-root>/Brownfield/Tenants)",
    )
    parser.add_argument(
        "--project-root",
        type=Path,
        default=ROOT,
        help=argparse.SUPPRESS,
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        tenant_key = safe_tenant_key(args.tenant_key)
        evidence_link = safe_evidence_link(args.evidence_link)
        snapshot_path = Path(args.snapshot).expanduser().resolve()
        snapshot = load_snapshot(snapshot_path)
        evidence_dir = snapshot_path.parent
        draft_path = evidence_dir / "tenant-profile-draft.md"
        tenant_root_base = args.tenant_root or args.project_root.resolve() / "Brownfield" / "Tenants"
        tenant_root = tenant_root_base.expanduser().resolve() / tenant_key
        report = {
            "TenantName": snapshot["Discovery"]["Tenant"].get("DisplayName"),
            "ExecutedAt": snapshot["GeneratedAtUtc"],
            "TenantContext": {
                "PrimaryDomain": snapshot["Discovery"]["Tenant"].get("PrimaryDomain")
            },
        }
        updated = update_discovery_documents(
            tenant_root,
            report,
            snapshot,
            args.project_root.resolve(),
            evidence_link=evidence_link,
        )
        generate_discovery_reports(
            snapshot,
            evidence_dir,
            evidence_dir / "collection-manifest.json",
            tenant_key,
            evidence_link,
        )
        apply_review(
            evidence_dir / "assessment-refresh.json",
            args.project_root.resolve(),
            True,
            tenant_root_base.expanduser().resolve(),
        )
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"Discovery import failed: {error}", file=sys.stderr)
        return 1

    print(f"Updated {len(updated)} tenant discovery documents for {tenant_key}.")
    print(f"Created review draft: {draft_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
