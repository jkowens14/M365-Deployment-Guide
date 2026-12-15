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

from apply_discovery_review import apply_review
from discovery_assessment import (
    update_discovery_documents,
    validate_discovery_snapshot,
)
from discovery_reports import generate_assessment_review
from priority_summary import AREA_CATEGORIES, update_priority_summary
from risk_register import (
    load_risk_register,
    normalize_risk_row,
    save_risk_register,
)

ROOT = Path(__file__).resolve().parents[1]
BROWNFIELD = ROOT / "Brownfield"
TENANTS = BROWNFIELD / "Tenants"
START = "<!-- MAESTER-MANAGED:START -->"
END = "<!-- MAESTER-MANAGED:END -->"
CURRENT_STATE_START = "<!-- MAESTER-CURRENT-STATE:START -->"
CURRENT_STATE_END = "<!-- MAESTER-CURRENT-STATE:END -->"
RELEVANT_RESULTS = {"Failed", "Investigate"}
ERROR_RESULTS = {"Error"}
ALL_RESULTS = {"Passed", "Failed", "Investigate", "Error", "Skipped", "NotRun"}
REMEDIATION_HEADERS = (
    "Maester Test ID",
    "Finding ID",
    "Risk ID",
    "Finding",
    "Category",
    "Category Source",
    "Suggested Priority",
    "Owner",
    "Status",
    "Target Date",
    "Validation Evidence",
    "Latest Maester Result",
    "Reference",
)
REPORT_COMPANION_SUFFIXES = (
    "-affected-objects.json",
    "-mfa-coverage.json",
    "-tenant-snapshot.json",
)
LEGACY_GAP_MATRIX_EVIDENCE_HEADER = "Maester Evidence (automated)"
GAP_MATRIX_NOTE = (
    "_Dated Maester observations in Current State are generated from directly matching "
    "test titles and service metadata and link to the report. They are not verified gap "
    "determinations. Maester observations refresh on later imports while manually entered "
    "current-state text is preserved. Validate observations, target state, gap, and priority._"
)
REFERENCE_TARGET_SUMMARY = (
    "Reference target: the approved Greenfield Microsoft 365 Business Premium "
    "architecture for a cloud-only office and shared-warehouse environment. The "
    "intended state uses Microsoft Entra ID, Intune, Defender for Business, and "
    "Exchange, SharePoint, OneDrive, and Teams with Zero Trust controls. Confirm "
    "applicability, licensing, and approved tenant-specific exceptions before "
    "treating these reference targets as requirements."
)
GAP_MATRIX_MATCHERS = {
    "MFA": re.compile(r"\b(?:MFA|multi[- ]factor(?: authentication)?)\b", re.IGNORECASE),
    "Break Glass Accounts": re.compile(
        r"\b(?:break[- ]glass|emergency access)\b", re.IGNORECASE
    ),
    "Conditional Access": re.compile(r"\bconditional access\b", re.IGNORECASE),
    "BitLocker": re.compile(r"\bbitlocker\b", re.IGNORECASE),
    "Defender": re.compile(r"\bdefender\b", re.IGNORECASE),
    "Intune": re.compile(r"\bintune\b", re.IGNORECASE),
    "Exchange Security": re.compile(
        r"\bexchange(?: online)?\b|\b(?:SPF|DKIM|DMARC)\b", re.IGNORECASE
    ),
    "Teams Governance": re.compile(r"\bteams\b", re.IGNORECASE),
    "SharePoint Governance": re.compile(
        r"\b(?:sharepoint|onedrive)\b", re.IGNORECASE
    ),
}
CURRENT_STATE_AREA_MATCHERS = {
    "Identity": re.compile(
        r"\b(?:MFA|multi[- ]factor|authentication|identity|conditional access|"
        r"break[- ]glass|emergency access|privileged|password|entra)\b",
        re.IGNORECASE,
    ),
    "Endpoint Management": re.compile(
        r"\b(?:intune|bitlocker|device|endpoint|compliance|autopilot|windows)\b",
        re.IGNORECASE,
    ),
    "Security": re.compile(
        r"\b(?:defender|security|ASR|EDR|vulnerability|threat|malware|secure score)\b",
        re.IGNORECASE,
    ),
    "Collaboration": re.compile(
        r"\b(?:exchange|sharepoint|onedrive|teams|mail flow|SPF|DKIM|DMARC)\b",
        re.IGNORECASE,
    ),
}


def remediation_area_for(test: dict) -> str:
    for fields in (("Title", "Name"), ("Block", "Product")):
        searchable = " ".join(str(test.get(field) or "") for field in fields)
        matches = [
            area
            for area, matcher in CURRENT_STATE_AREA_MATCHERS.items()
            if matcher.search(searchable)
        ]
        if matches:
            return matches[0] if len(matches) == 1 else "Unassigned / Other"
    return "Unassigned / Other"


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
        if not path.name.endswith(REPORT_COMPANION_SUFFIXES)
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


def count_label(count: int, singular: str) -> str:
    return f"{count} {singular}{'' if count == 1 else 's'}"


def parse_iso_datetime(value: str) -> datetime:
    normalized = value.replace("Z", "+00:00")
    normalized = re.sub(
        r"\.(\d+)(?=(?:[+-]\d{2}:\d{2})?$)",
        lambda match: "." + match.group(1)[:6].ljust(6, "0"),
        normalized,
    )
    return datetime.fromisoformat(normalized)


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


def tenant_snapshot_path(report_path: Path) -> Path:
    snapshot_path = report_path.with_name(f"{report_path.stem}-tenant-snapshot.json")
    if snapshot_path.is_file():
        return snapshot_path
    return report_path.with_name(f"{report_path.stem}-mfa-coverage.json")


def validate_available_snapshot_sections(summary: dict, summary_path: Path) -> None:
    def validate_counts(section: dict, fields: tuple[str, ...], label: str) -> None:
        for field in fields:
            value = section.get(field)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError(f"Invalid {label}.{field}: {summary_path}")

    for field in ("EnabledGuestCount", "DisabledAccountCount"):
        if field in summary:
            validate_counts(summary, (field,), "tenant snapshot")
    if "UserCount" in summary:
        validate_counts(summary, ("UserCount",), "tenant snapshot")
    license_count_fields = ("LicensedUserCount", "UnlicensedUserCount")
    if any(field in summary for field in license_count_fields):
        if not all(field in summary for field in license_count_fields):
            raise ValueError(f"Incomplete license counts in tenant snapshot: {summary_path}")
        validate_counts(summary, license_count_fields, "tenant snapshot")
        if sum(summary[field] for field in license_count_fields) != summary.get("UserCount"):
            raise ValueError(f"Inconsistent license counts in tenant snapshot: {summary_path}")
    user_type_counts = summary.get("UserTypeStatusCounts")
    if user_type_counts is not None:
        if not isinstance(user_type_counts, list):
            raise ValueError(f"Invalid user status counts in tenant snapshot: {summary_path}")
        for item in user_type_counts:
            if (
                not isinstance(item, dict)
                or not isinstance(item.get("UserType"), str)
                or not isinstance(item.get("AccountEnabled"), str)
            ):
                raise ValueError(f"Invalid user status count in tenant snapshot: {summary_path}")
            validate_counts(item, ("Count",), "UserTypeStatusCounts")
        if sum(item["Count"] for item in user_type_counts) != summary.get("UserCount"):
            raise ValueError(f"Inconsistent user status counts in tenant snapshot: {summary_path}")
    sku_counts = summary.get("AssignedSkuUserCounts")
    if sku_counts is not None:
        if not isinstance(sku_counts, list):
            raise ValueError(f"Invalid assigned SKU counts in tenant snapshot: {summary_path}")
        for item in sku_counts:
            if not isinstance(item, dict) or not isinstance(item.get("SkuId"), str):
                raise ValueError(f"Invalid assigned SKU count in tenant snapshot: {summary_path}")
            validate_counts(item, ("AssignedUserCount",), "AssignedSkuUserCounts")

    conditional_access = summary.get("ConditionalAccess")
    if conditional_access is not None:
        if not isinstance(conditional_access, dict):
            raise ValueError(f"Invalid ConditionalAccess data in tenant snapshot: {summary_path}")
        conditional_access_status = conditional_access.get("Status", "Available")
        if conditional_access_status == "Available":
            validate_counts(
                conditional_access,
                ("EnabledPolicyCount", "ReportOnlyPolicyCount", "DisabledPolicyCount"),
                "ConditionalAccess",
            )
        elif (
            conditional_access_status != "Unavailable"
            or any(
                conditional_access.get(field) is not None
                for field in ("EnabledPolicyCount", "ReportOnlyPolicyCount", "DisabledPolicyCount")
            )
            or not isinstance(conditional_access.get("FailureReason"), str)
            or not conditional_access["FailureReason"].strip()
        ):
            raise ValueError(f"Invalid ConditionalAccess status: {summary_path}")

    domains = summary.get("Domains")
    if domains is not None:
        if not isinstance(domains, dict):
            raise ValueError(f"Invalid Domains data in tenant snapshot: {summary_path}")
        if domains.get("Status") == "Available":
            validate_counts(domains, ("VerifiedDomainCount", "DefaultDomainCount"), "Domains")
        elif (
            domains.get("Status") != "Unavailable"
            or not isinstance(domains.get("FailureReason"), str)
            or not domains["FailureReason"].strip()
        ):
            raise ValueError(f"Invalid Domains status: {summary_path}")

    devices = summary.get("ManagedDevices")
    if devices is not None:
        if not isinstance(devices, dict):
            raise ValueError(f"Invalid ManagedDevices data in tenant snapshot: {summary_path}")
        if devices.get("Status") == "Available":
            fields = (
                "DeviceRecordCount",
                "WindowsDeviceRecordCount",
                "CompliantDeviceCount",
                "NoncompliantDeviceCount",
                "OtherComplianceStateDeviceCount",
                "EncryptedDeviceCount",
                "UnencryptedDeviceCount",
                "EncryptionStateUnavailableDeviceCount",
            )
            validate_counts(devices, fields, "ManagedDevices")
            total = devices["DeviceRecordCount"]
            if (
                devices["WindowsDeviceRecordCount"] > total
                or devices["CompliantDeviceCount"]
                + devices["NoncompliantDeviceCount"]
                + devices["OtherComplianceStateDeviceCount"]
                != total
                or devices["EncryptedDeviceCount"]
                + devices["UnencryptedDeviceCount"]
                + devices["EncryptionStateUnavailableDeviceCount"]
                != total
            ):
                raise ValueError(f"Inconsistent managed-device counts: {summary_path}")
            operating_systems = devices.get("OperatingSystemCounts")
            if operating_systems is not None:
                if not isinstance(operating_systems, list):
                    raise ValueError(f"Invalid managed-device operating system counts: {summary_path}")
                for item in operating_systems:
                    if (
                        not isinstance(item, dict)
                        or not isinstance(item.get("OperatingSystem"), str)
                    ):
                        raise ValueError(f"Invalid managed-device operating system count: {summary_path}")
                    validate_counts(item, ("Count",), "ManagedDevices.OperatingSystemCounts")
                if sum(item["Count"] for item in operating_systems) != total:
                    raise ValueError(f"Inconsistent managed-device operating system counts: {summary_path}")
            os_compliance_counts = devices.get("OperatingSystemComplianceCounts")
            if os_compliance_counts is not None:
                if not isinstance(os_compliance_counts, list):
                    raise ValueError(f"Invalid operating-system compliance counts: {summary_path}")
                for item in os_compliance_counts:
                    if (
                        not isinstance(item, dict)
                        or not isinstance(item.get("OperatingSystem"), str)
                        or not isinstance(item.get("ComplianceState"), str)
                    ):
                        raise ValueError(f"Invalid operating-system compliance count: {summary_path}")
                    validate_counts(item, ("Count",), "ManagedDevices.OperatingSystemComplianceCounts")
                if sum(item["Count"] for item in os_compliance_counts) != total:
                    raise ValueError(f"Inconsistent operating-system compliance counts: {summary_path}")
        elif (
            devices.get("Status") != "Unavailable"
            or not isinstance(devices.get("FailureReason"), str)
            or not devices["FailureReason"].strip()
        ):
            raise ValueError(f"Invalid ManagedDevices status: {summary_path}")

    teams = summary.get("Teams")
    if teams is not None:
        if not isinstance(teams, dict):
            raise ValueError(f"Invalid Teams data in tenant snapshot: {summary_path}")
        if teams.get("Status") == "Available":
            validate_counts(teams, ("TeamCount",), "Teams")
        elif (
            teams.get("Status") != "Unavailable"
            or not isinstance(teams.get("FailureReason"), str)
            or not teams["FailureReason"].strip()
        ):
            raise ValueError(f"Invalid Teams status: {summary_path}")

    secure_score = summary.get("SecureScore")
    if secure_score is not None:
        if not isinstance(secure_score, dict):
            raise ValueError(f"Invalid SecureScore data in tenant snapshot: {summary_path}")
        if secure_score.get("Status") == "Available":
            for field in ("CurrentScore", "MaximumScore"):
                value = secure_score.get(field)
                if value is not None and (
                    isinstance(value, bool)
                    or not isinstance(value, (int, float))
                    or value < 0
                ):
                    raise ValueError(f"Invalid SecureScore.{field}: {summary_path}")
        elif (
            secure_score.get("Status") != "Unavailable"
            or not isinstance(secure_score.get("FailureReason"), str)
            or not secure_score["FailureReason"].strip()
        ):
            raise ValueError(f"Invalid SecureScore status: {summary_path}")


def load_tenant_snapshot(report_path: Path) -> dict | None:
    summary_path = tenant_snapshot_path(report_path)
    if not summary_path.is_file():
        return None
    with summary_path.open(encoding="utf-8") as handle:
        summary = json.load(handle)
    if not isinstance(summary, dict) or summary.get("SchemaVersion") != 1:
        raise ValueError(f"Invalid tenant snapshot: {summary_path}")
    if "Discovery" in summary:
        validate_discovery_snapshot(summary["Discovery"], summary_path)
    if summary.get("Status") == "Unavailable":
        if (
            not isinstance(summary.get("GeneratedAtUtc"), str)
            or not summary.get("TenantId")
            or summary.get("Population") != "Enabled member users"
            or not isinstance(summary.get("FailureReason"), str)
            or not summary["FailureReason"].strip()
        ):
            raise ValueError(f"Invalid unavailable tenant snapshot: {summary_path}")
        try:
            parse_iso_datetime(summary["GeneratedAtUtc"])
        except ValueError as error:
            raise ValueError(
                f"Invalid GeneratedAtUtc in tenant snapshot: {summary_path}"
            ) from error
        for field in ("EnabledGuestCount", "DisabledAccountCount"):
            if field in summary and (
                isinstance(summary[field], bool)
                or not isinstance(summary[field], int)
                or summary[field] < 0
            ):
                raise ValueError(f"Invalid {field} in tenant snapshot: {summary_path}")
        conditional_access = summary.get("ConditionalAccess")
        if conditional_access is not None:
            if not isinstance(conditional_access, dict):
                raise ValueError(f"Invalid ConditionalAccess data in tenant snapshot: {summary_path}")
            for field in ("EnabledPolicyCount", "ReportOnlyPolicyCount", "DisabledPolicyCount"):
                value = conditional_access.get(field)
                if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                    raise ValueError(f"Invalid ConditionalAccess.{field}: {summary_path}")
        managed_devices = summary.get("ManagedDevices")
        if managed_devices is not None:
            if not isinstance(managed_devices, dict):
                raise ValueError(f"Invalid ManagedDevices data in tenant snapshot: {summary_path}")
            if managed_devices.get("Status") == "Available":
                device_fields = (
                    "DeviceRecordCount",
                    "WindowsDeviceRecordCount",
                    "CompliantDeviceCount",
                    "NoncompliantDeviceCount",
                    "OtherComplianceStateDeviceCount",
                    "EncryptedDeviceCount",
                    "UnencryptedDeviceCount",
                    "EncryptionStateUnavailableDeviceCount",
                )
                for field in device_fields:
                    value = managed_devices.get(field)
                    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                        raise ValueError(f"Invalid ManagedDevices.{field}: {summary_path}")
                total_devices = managed_devices["DeviceRecordCount"]
                if (
                    managed_devices["WindowsDeviceRecordCount"] > total_devices
                    or managed_devices["CompliantDeviceCount"]
                    + managed_devices["NoncompliantDeviceCount"]
                    + managed_devices["OtherComplianceStateDeviceCount"]
                    != total_devices
                    or managed_devices["EncryptedDeviceCount"]
                    + managed_devices["UnencryptedDeviceCount"]
                    + managed_devices["EncryptionStateUnavailableDeviceCount"]
                    != total_devices
                ):
                    raise ValueError(f"Inconsistent managed-device counts: {summary_path}")
                operating_systems = managed_devices.get("OperatingSystemCounts")
                if operating_systems is not None:
                    if not isinstance(operating_systems, list):
                        raise ValueError(f"Invalid managed-device operating system counts: {summary_path}")
                    for item in operating_systems:
                        if (
                            not isinstance(item, dict)
                            or not isinstance(item.get("OperatingSystem"), str)
                        ):
                            raise ValueError(f"Invalid managed-device operating system count: {summary_path}")
                        value = item.get("Count")
                        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                            raise ValueError(f"Invalid managed-device operating system count: {summary_path}")
                    if sum(item["Count"] for item in operating_systems) != total_devices:
                        raise ValueError(f"Inconsistent managed-device operating system counts: {summary_path}")
            elif (
                managed_devices.get("Status") != "Unavailable"
                or not isinstance(managed_devices.get("FailureReason"), str)
            ):
                raise ValueError(f"Invalid ManagedDevices status: {summary_path}")
        for section_name, count_field in (("Teams", "TeamCount"),):
            section = summary.get(section_name)
            if section is not None:
                if not isinstance(section, dict):
                    raise ValueError(f"Invalid {section_name} data in tenant snapshot: {summary_path}")
                if section.get("Status") == "Available":
                    value = section.get(count_field)
                    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                        raise ValueError(f"Invalid {section_name}.{count_field}: {summary_path}")
                elif (
                    section.get("Status") != "Unavailable"
                    or not isinstance(section.get("FailureReason"), str)
                ):
                    raise ValueError(f"Invalid {section_name} status: {summary_path}")
        secure_score = summary.get("SecureScore")
        if secure_score is not None:
            if not isinstance(secure_score, dict):
                raise ValueError(f"Invalid SecureScore data in tenant snapshot: {summary_path}")
            if secure_score.get("Status") == "Available":
                for field in ("CurrentScore", "MaximumScore"):
                    value = secure_score.get(field)
                    if (
                        value is not None
                        and (
                            isinstance(value, bool)
                            or not isinstance(value, (int, float))
                            or value < 0
                        )
                    ):
                        raise ValueError(f"Invalid SecureScore.{field}: {summary_path}")
            elif (
                secure_score.get("Status") != "Unavailable"
                or not isinstance(secure_score.get("FailureReason"), str)
            ):
                raise ValueError(f"Invalid SecureScore status: {summary_path}")
        domains = summary.get("Domains")
        if domains is not None:
            if not isinstance(domains, dict):
                raise ValueError(f"Invalid Domains data in tenant snapshot: {summary_path}")
            if domains.get("Status") == "Available":
                for field in ("VerifiedDomainCount", "DefaultDomainCount"):
                    value = domains.get(field)
                    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                        raise ValueError(f"Invalid Domains.{field}: {summary_path}")
            elif (
                domains.get("Status") != "Unavailable"
                or not isinstance(domains.get("FailureReason"), str)
            ):
                raise ValueError(f"Invalid Domains status: {summary_path}")
        return summary
    validate_available_snapshot_sections(summary, summary_path)
    count_fields = ("EnabledMemberCount", "RegistrationDetailsUnavailableCount")
    for field in count_fields:
        value = summary.get(field)
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(f"Invalid {field} in tenant snapshot: {summary_path}")
    enabled = summary["EnabledMemberCount"]
    license_count_fields = ("LicensedUserCount", "UnlicensedUserCount")
    for field in license_count_fields:
        value = summary.get(field)
        if field in summary and (
            isinstance(value, bool) or not isinstance(value, int) or value < 0
        ):
            raise ValueError(f"Invalid {field} in tenant snapshot: {summary_path}")
    if any(field in summary for field in license_count_fields):
        if not all(field in summary for field in license_count_fields) or sum(
            summary[field] for field in license_count_fields
        ) != summary.get("UserCount"):
            raise ValueError(f"Inconsistent license counts in tenant snapshot: {summary_path}")
    registration_status = summary.get("RegistrationDetailsStatus", "Available")
    if registration_status not in {"Available", "Unavailable"}:
        raise ValueError(f"Invalid RegistrationDetailsStatus: {summary_path}")
    if registration_status == "Available":
        for field in ("MfaRegisteredCount", "MfaCapableCount", "MfaUnregisteredCount"):
            value = summary.get(field)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError(f"Invalid {field} in tenant snapshot: {summary_path}")
        if (
            summary["MfaRegisteredCount"]
            + summary["MfaUnregisteredCount"]
            + summary["RegistrationDetailsUnavailableCount"]
            != enabled
            or summary["MfaCapableCount"] > enabled
        ):
            raise ValueError(f"Inconsistent MFA registration counts: {summary_path}")
    elif (
        any(summary.get(field) is not None for field in (
            "MfaRegisteredCount",
            "MfaCapableCount",
            "MfaUnregisteredCount",
        ))
        or summary["RegistrationDetailsUnavailableCount"] != enabled
        or not isinstance(summary.get("RegistrationDetailsFailureReason"), str)
        or not summary["RegistrationDetailsFailureReason"].strip()
    ):
        raise ValueError(f"Inconsistent unavailable MFA registration data: {summary_path}")
    conditional_access = summary.get("ConditionalAccess", {})
    conditional_access_status = conditional_access.get("Status", "Available")
    conditional_access_count_fields = (
        "EnabledMfaPolicyCount",
        "MfaPolicyTargetedMemberCount",
        "MfaPolicyNotTargetedMemberCount",
        "EnabledAuthenticationStrengthPolicyCountNotCounted",
    )
    if conditional_access_status == "Available":
        for field in conditional_access_count_fields:
            value = summary.get(field)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError(f"Invalid {field} in tenant snapshot: {summary_path}")
        if (
            summary["MfaPolicyTargetedMemberCount"]
            + summary["MfaPolicyNotTargetedMemberCount"]
            != enabled
        ):
            raise ValueError(f"Inconsistent Conditional Access targeting: {summary_path}")
    elif any(summary.get(field) is not None for field in conditional_access_count_fields):
        raise ValueError(f"Inconsistent unavailable Conditional Access data: {summary_path}")
    if (
        not isinstance(summary.get("GeneratedAtUtc"), str)
        or not summary.get("TenantId")
        or summary.get("Population") != "Enabled member users"
    ):
        raise ValueError(f"Inconsistent tenant snapshot: {summary_path}")
    try:
        parse_iso_datetime(summary["GeneratedAtUtc"])
    except ValueError as error:
        raise ValueError(f"Invalid GeneratedAtUtc in tenant snapshot: {summary_path}") from error
    return summary


def report_time(report: dict) -> datetime:
    value = report.get("ExecutedAt")
    if not value:
        raise ValueError("Maester report is missing ExecutedAt")
    try:
        return parse_iso_datetime(value)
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
            if not path.name.endswith(REPORT_COMPANION_SUFFIXES)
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


def remove_managed_current_state(value: str) -> str:
    while CURRENT_STATE_START in value:
        start = value.index(CURRENT_STATE_START)
        end = value.find(CURRENT_STATE_END, start)
        if end < 0:
            raise ValueError("Current State contains an incomplete Maester marker")
        value = value[:start] + value[end + len(CURRENT_STATE_END):]
    return value.strip(" ;")


def fill_blank_reference_target_states(content: str, reference: str) -> str:
    areas = ("Identity", "Endpoint Management", "Security", "Collaboration")
    content_lines = content.splitlines()
    reference_lines = reference.splitlines()
    for area in areas:
        section_heading = f"# {area}"
        section_start = next(
            (i for i, line in enumerate(content_lines) if line.strip() == section_heading),
            None,
        )
        reference_start = next(
            (i for i, line in enumerate(reference_lines) if line.strip() == section_heading),
            None,
        )
        if section_start is None or reference_start is None:
            continue

        section_end = next(
            (
                i for i in range(section_start + 1, len(content_lines))
                if content_lines[i].startswith("# ")
            ),
            len(content_lines),
        )
        reference_end = next(
            (
                i for i in range(reference_start + 1, len(reference_lines))
                if reference_lines[i].startswith("# ")
            ),
            len(reference_lines),
        )
        target_index = next(
            (
                i for i in range(section_start + 1, section_end)
                if content_lines[i].strip() == "## Target State"
            ),
            None,
        )
        reference_target_index = next(
            (
                i for i in range(reference_start + 1, reference_end)
                if reference_lines[i].strip() == "## Target State"
            ),
            None,
        )
        if target_index is None or reference_target_index is None:
            continue

        target_end = next(
            (
                i for i in range(target_index + 1, section_end)
                if content_lines[i].startswith("## ")
            ),
            section_end,
        )
        reference_target_end = next(
            (
                i for i in range(reference_target_index + 1, reference_end)
                if reference_lines[i].startswith("## ")
            ),
            reference_end,
        )
        current_target = content_lines[target_index + 1:target_end]
        if "\n".join(current_target).strip() not in {"", "-"}:
            continue
        reference_target = reference_lines[reference_target_index + 1:reference_target_end]
        content_lines[target_index + 1:target_end] = reference_target

    return "\n".join(content_lines) + "\n"


def mfa_coverage_observation(
    summary: dict,
    report_path: Path,
    run_path: Path,
) -> str:
    summary_name = tenant_snapshot_path(report_path).name
    details_link = f"../Results/{run_path.name}/{summary_name}"
    date = summary.get("GeneratedAtUtc", "")[:10]
    if summary.get("Status") == "Unavailable":
        return (
            f"On {date}, the automated account and MFA information could not be "
            f"collected: {safe_text(summary['FailureReason'])}. "
            f"[See collection details]({details_link})"
        )

    total = summary["EnabledMemberCount"]
    conditional_access = summary.get("ConditionalAccess", {})
    conditional_access_status = conditional_access.get("Status", "Available")
    if conditional_access_status == "Available":
        policy_targeted = summary["MfaPolicyTargetedMemberCount"]
        policy_rate = f"{policy_targeted / total:.0%}" if total else "n/a"
        policy_observation = (
            f"There are {summary['EnabledMfaPolicyCount']} enabled Conditional Access "
            f"policies with an explicit MFA requirement. They target {policy_targeted} of "
            f"{count_label(total, 'enabled member account')} ({policy_rate}); conditions "
            "such as the app, location, device, and sign-in risk can limit when a policy applies. "
        )
    else:
        policy_observation = (
            "Conditional Access policy targeting could not be collected: "
            f"{safe_text(conditional_access['FailureReason']).rstrip('. ')}. "
        )
    if summary.get("RegistrationDetailsStatus", "Available") == "Unavailable":
        registration_observation = (
            f"MFA registration could not be checked for "
            f"{count_label(total, 'enabled member account')}. The report is unavailable "
            f"with the tenant's current license "
            f"or permissions. Details: "
            f"{safe_text(summary['RegistrationDetailsFailureReason']).rstrip('. ')}. "
        )
    else:
        registered = summary["MfaRegisteredCount"]
        capable = summary["MfaCapableCount"]
        unregistered = summary["MfaUnregisteredCount"]
        unavailable = summary["RegistrationDetailsUnavailableCount"]
        registration_rate = f"{registered / total:.0%}" if total else "n/a"
        member_accounts = count_label(total, "enabled member account")
        unregistered_accounts = count_label(unregistered, "account")
        unregistered_verb = "is" if unregistered == 1 else "are"
        unreported_accounts = count_label(unavailable, "account")
        unreported_verb = "has" if unavailable == 1 else "have"
        registration_observation = (
            f"{registered} of {member_accounts} ({registration_rate}) are registered "
            f"for MFA; {unregistered_accounts} {unregistered_verb} reported as not "
            f"registered, and {unreported_accounts} {unreported_verb} no registration "
            f"status. Microsoft reports {count_label(capable, 'account')} as having "
            f"a method that can be used for MFA. "
        )
    observation = (
        f"On {date}, {registration_observation}{policy_observation}"
        f"[View the account counts]({details_link})"
    )
    if conditional_access_status != "Available":
        return observation
    auth_strength_count = summary["EnabledAuthenticationStrengthPolicyCountNotCounted"]
    if auth_strength_count:
        policy_word = "policy" if auth_strength_count == 1 else "policies"
        pronoun = "it is" if auth_strength_count == 1 else "they are"
        observation += (
            f" There {'is' if auth_strength_count == 1 else 'are'} also "
            f"{auth_strength_count} enabled {policy_word} using an authentication "
            f"strength; {pronoun} not included in this MFA count."
        )
    return observation


def tenant_snapshot_observations(
    summary: dict | None,
    report_path: Path,
    run_path: Path,
) -> dict[str, list[str]]:
    observations: dict[str, list[str]] = {
        area: [] for area in CURRENT_STATE_AREA_MATCHERS
    }
    if not summary:
        return observations

    snapshot_link = (
        f"../Results/{run_path.name}/{tenant_snapshot_path(report_path).name}"
    )
    date = summary.get("GeneratedAtUtc", "")[:10]
    if summary.get("Status") == "Unavailable":
        observations["Identity"].append(
            f"The automated directory and account summary could not be collected: "
            f"{safe_text(summary.get('FailureReason'))}. "
            f"[See collection details]({snapshot_link})"
        )
        return observations

    users = (
        f"On {date}, the directory lists "
        f"{count_label(summary['EnabledMemberCount'], 'enabled member account')}"
    )
    if "EnabledGuestCount" in summary:
        count = summary["EnabledGuestCount"]
        users += f", {count_label(count, 'enabled guest account')}"
    if "DisabledAccountCount" in summary:
        count = summary["DisabledAccountCount"]
        users += f", and {count_label(count, 'disabled account')}"
    domains = summary.get("Domains")
    if domains:
        if domains.get("Status") == "Available":
            users += (
                f". {domains['VerifiedDomainCount']} domain"
                f"{'s are' if domains['VerifiedDomainCount'] != 1 else ' is'} verified, "
                f"and {domains['DefaultDomainCount']} "
                f"{'are' if domains['DefaultDomainCount'] != 1 else 'is'} set as the default"
            )
        else:
            users += (
                f". Domain verification details could not be collected: "
                f"{safe_text(domains.get('FailureReason'))}"
            )
    conditional_access = summary.get("ConditionalAccess")
    if conditional_access:
        users += (
            f". The tenant has {conditional_access['EnabledPolicyCount']} enabled "
            f"Conditional Access polic"
            f"{'ies' if conditional_access['EnabledPolicyCount'] != 1 else 'y'}, "
            f"{conditional_access['ReportOnlyPolicyCount']} in report-only mode, "
            f"and {conditional_access['DisabledPolicyCount']} disabled policies"
        )
    users += f". [View the directory summary]({snapshot_link})"
    observations["Identity"].append(users)
    observations["Identity"].append(
        mfa_coverage_observation(summary, report_path, run_path)
    )

    devices = summary.get("ManagedDevices")
    if devices:
        if devices.get("Status") == "Available":
            observations["Endpoint Management"].append(
                f"On {date}, Intune lists {devices['DeviceRecordCount']} managed "
                f"device records, including {devices['WindowsDeviceRecordCount']} "
                f"Windows devices. The reported compliance status is compliant for "
                f"{devices['CompliantDeviceCount']} record"
                f"{'s' if devices['CompliantDeviceCount'] != 1 else ''}, "
                f"noncompliant for {devices['NoncompliantDeviceCount']}, and unknown "
                f"or other for {devices['OtherComplianceStateDeviceCount']}. "
                f"Encryption is reported as enabled on "
                f"{devices['EncryptedDeviceCount']}, disabled on "
                f"{devices['UnencryptedDeviceCount']}, and unavailable for "
                f"{devices['EncryptionStateUnavailableDeviceCount']}. These are "
                f"Intune records, not a verified count of physical devices. "
                f"[View the device summary]({snapshot_link})"
            )
        else:
            observations["Endpoint Management"].append(
                f"Intune device information could not be collected: "
                f"{safe_text(devices.get('FailureReason'))}. "
                f"[See collection details]({snapshot_link})"
            )

    secure_score = summary.get("SecureScore")
    if secure_score:
        if (
            secure_score.get("Status") == "Available"
            and secure_score.get("CurrentScore") is not None
            and secure_score.get("MaximumScore")
        ):
            current = secure_score["CurrentScore"]
            maximum = secure_score["MaximumScore"]
            percent = current / maximum * 100
            captured = secure_score.get("CapturedAtUtc") or date
            observations["Security"].append(
                f"As of {safe_text(captured)}, Microsoft's security posture score "
                f"is {current:g} out of {maximum:g} ({percent:.0f}%). This is an "
                f"indicator, not a compliance pass/fail result. "
                f"[View the score details]({snapshot_link})"
            )
        else:
            reason = secure_score.get("FailureReason") or "No score was returned."
            observations["Security"].append(
                f"Microsoft's security posture score could not be collected: "
                f"{safe_text(reason)}. [See collection details]({snapshot_link})"
            )

    teams = summary.get("Teams")
    if teams:
        if teams.get("Status") == "Available":
            observations["Collaboration"].append(
                f"On {date}, {teams['TeamCount']} Microsoft 365 group"
                f"{'s are' if teams['TeamCount'] != 1 else ' is'} connected to "
                f"Teams. This count does not assess Teams settings or policies. "
                f"[View the group summary]({snapshot_link})"
            )
        else:
            observations["Collaboration"].append(
                f"The number of groups connected to Teams could not be collected: "
                f"{safe_text(teams.get('FailureReason'))}. "
                f"[See collection details]({snapshot_link})"
            )
    return observations


def update_current_state_sections(
    content: str,
    report: dict,
    executed: datetime,
    report_path: Path,
    run_path: Path,
    tenant_snapshot: dict | None,
) -> str:
    snapshot_observations = tenant_snapshot_observations(
        tenant_snapshot,
        report_path,
        run_path,
    )
    mapped_tests: dict[str, list[dict]] = {
        area: [] for area in CURRENT_STATE_AREA_MATCHERS
    }
    for test in report["Tests"]:
        searchable = " ".join(
            str(test.get(field) or "")
            for field in ("Id", "Title", "Name", "Block", "Product")
        )
        for area, matcher in CURRENT_STATE_AREA_MATCHERS.items():
            if matcher.search(searchable):
                mapped_tests[area].append(test)

    lines = content.splitlines()
    report_link = f"../Results/{run_path.name}/{report_path.name}"
    for area, matcher in CURRENT_STATE_AREA_MATCHERS.items():
        section_start = next(
            (i for i, line in enumerate(lines) if line.strip() == f"# {area}"),
            None,
        )
        if section_start is None:
            continue
        section_end = next(
            (i for i in range(section_start + 1, len(lines)) if lines[i].startswith("# ")),
            len(lines),
        )
        current_heading = next(
            (
                i for i in range(section_start + 1, section_end)
                if lines[i].strip() == "## Current State"
            ),
            None,
        )
        if current_heading is None:
            continue
        current_end = next(
            (
                i for i in range(current_heading + 1, section_end)
                if lines[i].startswith("## ")
            ),
            section_end,
        )
        existing = remove_managed_current_state(
            "\n".join(lines[current_heading + 1:current_end])
        )
        if existing == "-":
            existing = ""

        tests = mapped_tests[area]
        if tests:
            counts = {
                result: sum(test["Result"] == result for test in tests)
                for result in ("Passed", "Failed", "Investigate", "Error", "Skipped", "NotRun")
            }
            result_phrases = {
                "Passed": ("passed", "passed"),
                "Failed": ("flagged a possible issue", "flagged possible issues"),
                "Investigate": ("needs manual review", "need manual review"),
                "Error": ("could not be checked because of an error", "could not be checked because of errors"),
                "Skipped": ("was skipped", "were skipped"),
                "NotRun": ("was not run", "were not run"),
            }
            result_summary = ", ".join(
                f"{count} {result_phrases[result][0 if count == 1 else 1]}"
                for result, count in counts.items()
                if count
            )
            total_tests = sum(counts.values())
            checks = "check" if total_tests == 1 else "checks"
            observations = [
                f"On {executed.date().isoformat()}, Maester reported on "
                f"{total_tests} {area.lower()}-related {checks}: "
                f"{result_summary}. These automated results need review; a possible "
                f"issue is not a confirmed gap, and skipped or unrun checks leave "
                f"the state unknown. [Review the detailed report]({report_link})"
            ]
        else:
            observations = [
                f"The report contains no tests clearly associated with {area} for "
                f"this run. That does not confirm whether the controls are present. "
                f"[Review the detailed report]({report_link})"
            ]
        observations.extend(snapshot_observations[area])
        managed = (
            f"{CURRENT_STATE_START}\n"
            + "\n".join(f"- {observation}" for observation in observations)
            + f"\n{CURRENT_STATE_END}"
        )
        replacement = f"{existing}\n\n{managed}" if existing else managed
        lines[current_heading + 1:current_end] = ["", replacement, ""]

    return "\n".join(lines) + "\n"


def update_gap_matrix(
    content: str,
    report: dict,
    executed: datetime,
    report_path: Path,
    run_path: Path,
    tenant_snapshot: dict | None = None,
) -> str:
    mapped_tests: dict[str, list[dict]] = {
        area: [] for area in GAP_MATRIX_MATCHERS
    }
    for test in report["Tests"]:
        searchable = " ".join(
            str(test.get(field) or "")
            for field in ("Id", "Title", "Name", "Block", "Product")
        )
        for area, matcher in GAP_MATRIX_MATCHERS.items():
            if matcher.search(searchable):
                mapped_tests[area].append(test)

    current_state_by_area = {}
    source_link = f"../Results/{run_path.name}/{report_path.name}"
    for area, tests in mapped_tests.items():
        if not tests:
            continue
        counts = {
            result: sum(1 for test in tests if test["Result"] == result)
            for result in ("Passed", "Failed", "Investigate", "Error", "Skipped", "NotRun")
        }
        summary = ", ".join(
            f"{result}: {count}"
            for result, count in counts.items()
            if count
        )
        qualifications = []
        if counts["Failed"] or counts["Investigate"]:
            qualifications.append("failed or investigate results require verification")
        if counts["Error"] or counts["Skipped"] or counts["NotRun"]:
            qualifications.append("evaluation incomplete; current state is not established")
        if not qualifications:
            qualifications.append("passing tests do not prove full coverage")
        notes = []
        for result in ("Failed", "Investigate", "Error"):
            test_ids = [
                safe_text(test["Id"])
                for test in tests
                if test["Result"] == result
            ]
            if test_ids:
                shown = ", ".join(test_ids[:4])
                if len(test_ids) > 4:
                    shown += f", +{len(test_ids) - 4} more"
                notes.append(f"{result} tests: {shown}")
        details = "; ".join(notes + qualifications)
        current_state_by_area[area] = (
            f"Maester-observed ({executed.date().isoformat()}): {summary}; "
            f"{details}. [Source report]({source_link})"
        )
    if tenant_snapshot:
        mfa_observation = mfa_coverage_observation(
            tenant_snapshot,
            report_path,
            run_path,
        )
        if tenant_snapshot.get("Status") == "Unavailable" and "MFA" in current_state_by_area:
            mfa_observation += f" Maester test observation: {current_state_by_area['MFA']}"
        current_state_by_area["MFA"] = mfa_observation

    lines = content.splitlines()
    heading_index = next(
        (index for index, line in enumerate(lines) if line.strip() == "# Gap Matrix"),
        None,
    )
    if heading_index is None:
        raise ValueError("Current-state template is missing the # Gap Matrix heading")
    table_start = next(
        (
            index
            for index in range(heading_index + 1, len(lines))
            if lines[index].strip().startswith("|")
        ),
        None,
    )
    if table_start is None:
        raise ValueError("Gap Matrix is missing its table")
    table_end = table_start
    while table_end < len(lines) and lines[table_end].strip().startswith("|"):
        table_end += 1

    table = [split_markdown_row(line) for line in lines[table_start:table_end]]
    headers = table[0]
    if len(table) < 2 or "Area" not in headers:
        raise ValueError("Gap Matrix table must have an Area column and separator row")
    if LEGACY_GAP_MATRIX_EVIDENCE_HEADER in headers:
        legacy_index = headers.index(LEGACY_GAP_MATRIX_EVIDENCE_HEADER)
        del headers[legacy_index]
        for row in table[1:]:
            if len(row) != len(headers) + 1:
                raise ValueError(
                    "Legacy Maester evidence column has an invalid number of cells"
                )
            del row[legacy_index]
    area_index = headers.index("Area")
    if "Current State" not in headers:
        raise ValueError("Gap Matrix table must have a Current State column")
    current_state_index = headers.index("Current State")

    for row in table[2:]:
        if len(row) != len(headers):
            raise ValueError("Gap Matrix contains a row with an invalid number of columns")
        previous_state = remove_managed_current_state(row[current_state_index])
        observation = current_state_by_area.get(row[area_index], "")
        if observation:
            generated = f"{CURRENT_STATE_START}{observation}{CURRENT_STATE_END}"
            row[current_state_index] = (
                f"{previous_state}; {generated}" if previous_state else generated
            )
        else:
            row[current_state_index] = previous_state

    updated_table = table_lines(headers, table[2:])
    lines[table_start:table_end] = updated_table
    note_index = next(
        (
            index
            for index in range(table_start + len(updated_table), len(lines))
            if lines[index].startswith(
                ("_Maester Evidence is generated", "_Dated Maester observations")
            )
        ),
        None,
    )
    if note_index is not None:
        lines[note_index] = GAP_MATRIX_NOTE
    elif GAP_MATRIX_NOTE not in lines:
        lines[table_start + len(updated_table):table_start + len(updated_table)] = [
            "",
            GAP_MATRIX_NOTE,
        ]
    return "\n".join(lines) + "\n"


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
        remediation = dict(zip(REMEDIATION_HEADERS, row))
        priority = remediation["Suggested Priority"]
        status = remediation["Status"]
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


def remove_default_priority_placeholders(content: str) -> str:
    return re.sub(
        r"(?m)^## Priority\n\nP1 / P2 / P3 / P4\n",
        "",
        content,
    )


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
    tenant_snapshot: dict | None = None,
) -> None:
    reference_template = (BROWNFIELD / "Current-State-vs-Target-State.md").read_text(
        encoding="utf-8"
    )
    template = target.read_text(encoding="utf-8") if target.exists() else reference_template
    template = fill_blank_reference_target_states(template, reference_template)
    template = remove_default_priority_placeholders(template)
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
    for previous_summary in (
        "Summary of desired state based on organizational standards and reference architecture.",
        "Compare tenant configuration with the organization's approved standards and "
        "target architecture. Maester baselines are evidence sources, not a substitute "
        "for an approved tenant-specific target state.",
    ):
        template = template.replace(previous_summary, REFERENCE_TARGET_SUMMARY, 1)
    template = update_gap_matrix(
        template,
        report,
        executed,
        report_path,
        run_path,
        tenant_snapshot,
    )
    template = update_current_state_sections(
        template,
        report,
        executed,
        report_path,
        run_path,
        tenant_snapshot,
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
        if archived_report.name.endswith(REPORT_COMPANION_SUFFIXES):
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
    _, _, existing_rows, _ = load_risk_register(target)
    existing = {
        row["Maester Test ID"]: row
        for row in existing_rows.values()
        if row["Maester Test ID"]
    }
    manual_rows = [
        row
        for row in existing_rows.values()
        if not row["Maester Test ID"]
    ]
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
    rows = []
    for test_id in sorted(tracked_ids):
        current = current_tests.get(test_id)
        previous = previous_tests.get(test_id)
        source = current or previous
        if not source:
            continue
        old = existing.get(test_id, {})
        current_status = current.get("Result") if current else "Not in latest run"
        previous_status = previous.get("Result") if previous else None
        risk_status = old.get("Risk Status", "Needs Assessment")
        if (
            current_status in RELEVANT_RESULTS
            and risk_status in {"Closed", "Mitigated - Verify"}
        ):
            risk_status = "Reopened"
        severity = source.get("Severity") or "Info"
        suggested = priority_for(severity)
        risk_id = old.get("Risk ID") or f"R-MAE-{re.sub(r'[^A-Za-z0-9]+', '-', test_id).strip('-')}"
        title = safe_text(source.get("Title") or source.get("Name") or "")
        first_seen = old.get("First Seen") or (report_time(report).date().isoformat() if current_status in RELEVANT_RESULTS else "")
        last_seen = report_time(report).date().isoformat() if current and current_status in RELEVANT_RESULTS else old.get("Last Seen", "")
        category_source = old.get("Category Source", "Automatic")
        category = old.get("Category", "")
        if category_source != "Manual" or category not in AREA_CATEGORIES:
            category = remediation_area_for(source)
            category_source = "Automatic"
        help_url = source.get("HelpUrl") or ""
        reference = f"[Maester test]({help_url})" if help_url else "Maester test"
        row = dict(old)
        row.update({
            "Maester Test ID": safe_text(test_id),
            "Risk ID": safe_text(risk_id),
            "Finding": title,
            "Category": category,
            "Category Source": category_source,
            "Latest Result": safe_text(current_status),
            "Maester Severity": safe_text(severity),
            "Suggested Priority": suggested,
            "Risk Status": safe_text(risk_status),
            "First Seen": safe_text(first_seen),
            "Last Seen": safe_text(last_seen),
            "Reference": reference,
            "Remediation ID": old.get("Remediation ID") or f"REM-MAE-{re.sub(r'[^A-Za-z0-9]+', '-', test_id).strip('-')}",
        })
        rows.append(normalize_risk_row(row))

    latest_source = (
        f"**Latest source:** [Maester result](../Results/{run_path.name}/{report_path.name})"
    )
    if not target.exists():
        intro = template_path.read_text(encoding="utf-8").split(START, 1)[0].rstrip()
        intro = intro.replace(
            "(../Assessment-Framework/", "(../../../Assessment-Framework/"
        ).replace(
            "(../Remediation-Roadmap/", "(../../../Remediation-Roadmap/"
        )
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(intro + "\n\n", encoding="utf-8")
    save_risk_register(target, [*rows, *manual_rows], latest_source)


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
    headers = list(REMEDIATION_HEADERS)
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
        if (
            old.get("Category Source") == "Manual"
            and old.get("Category") in AREA_CATEGORIES
        ):
            category = old["Category"]
            category_source = "Manual"
        else:
            category = remediation_area_for(source)
            category_source = "Automatic"
        rows.append([
            safe_text(test_id), safe_text(finding_id), safe_text(risk_id),
            safe_text(source.get("Title") or source.get("Name") or ""),
            category, category_source,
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
                stem = report_path.name.removesuffix(".json")
                for companion in report_path.parent.glob(f"{stem}*"):
                    destination = archived.parent / companion.name
                    if (
                        companion.is_file()
                        and companion.resolve() != destination.resolve()
                    ):
                        shutil.copy2(companion, destination)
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
        tenant_snapshot = load_tenant_snapshot(report_path)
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
            tenant_snapshot,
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
        update_discovery_documents(
            tenant_root,
            report,
            tenant_snapshot,
            ROOT,
        )
        _, remediation_rows = parse_managed_table(
            assessments / "Remediation-Tracker.md"
        )
        update_priority_summary(
            assessments / "Current-State-vs-Target-State.md",
            (
                (
                    row.get("Category", "Unassigned / Other"),
                    row.get("Suggested Priority", ""),
                    row.get("Status", ""),
                )
                for row in remediation_rows.values()
            ),
        )
        if tenant_snapshot:
            snapshot_discovery = tenant_snapshot.get("Discovery", {})
            snapshot_tenant = (
                snapshot_discovery.get("Tenant", {})
                if isinstance(snapshot_discovery, dict)
                else {}
            )
            review_path = generate_assessment_review(
                tenant_snapshot,
                run_path,
                tenant_key,
                tenant_name=report.get("TenantName"),
                primary_domain=(
                    snapshot_tenant.get("PrimaryDomain")
                    or context.get("PrimaryDomain")
                ),
            )
            apply_review(review_path, ROOT, True, TENANTS)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"Maester import failed: {error}", file=sys.stderr)
        return 1

    print(f"Updated tenant assessment: {tenant_root}")
    print(f"Archived Maester evidence: {run_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
