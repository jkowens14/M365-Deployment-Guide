"""Generate aggregate discovery reports and a review-only assessment refresh."""

from __future__ import annotations

import csv
import json
from pathlib import Path


POLICY_EXPORTS = {
    "conditional-access-policies.json",
    "authentication-methods-policy.json",
    "intune-compliance-policies.json",
    "intune-device-configurations.json",
    "secure-score-latest.json",
    "secure-score-control-profiles.json",
    "sharepoint-root-site.json",
}

DETAILED_EXPORTS = {
    "users-detailed.json",
    "managed-devices-detailed.json",
    "authentication-registration-detailed.json",
    "microsoft-365-groups-detailed.json",
    "directory-role-members-detailed.json",
}

GENERATED_REPORTS = {
    "verified-domains.csv",
    "license-summary.csv",
    "user-summary.csv",
    "role-summary.csv",
    "conditional-access-summary.csv",
    "mfa-registration-summary.csv",
    "device-summary.csv",
    "tenant-summary.json",
    "collection-summary.md",
    "tenant-profile-draft.md",
    "assessment-refresh.json",
    "assessment-refresh-review.md",
}


def _write_csv(path: Path, fields: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _source_status(snapshot: dict, section: str) -> str:
    section = {
        "Organization": "Tenant",
        "Directory roles": "DirectoryRoles",
        "Managed devices": "ManagedDevices",
    }.get(section, section)
    if section == "UserInventory":
        return "Unavailable" if snapshot.get("Status") == "Unavailable" else "Available"
    if section == "MfaRegistration":
        return snapshot.get("RegistrationDetailsStatus", "Unavailable")
    if section == "ConditionalAccess":
        status = snapshot.get("ConditionalAccess", {}).get("Status")
        if status:
            return status
        return "Unavailable" if snapshot.get("Status") == "Unavailable" else "Available"
    if section in snapshot:
        return snapshot[section].get("Status", "Unavailable")
    return snapshot.get("Discovery", {}).get(section, {}).get("Status", "Unavailable")


def _source_statuses(snapshot: dict) -> dict[str, str]:
    return {
        "Organization": _source_status(snapshot, "Tenant"),
        "Licensing": _source_status(snapshot, "Licensing"),
        "Directory roles": _source_status(snapshot, "DirectoryRoles"),
        "User inventory": _source_status(snapshot, "UserInventory"),
        "MFA registration": _source_status(snapshot, "MfaRegistration"),
        "Conditional Access": _source_status(snapshot, "ConditionalAccess"),
        "Managed devices": _source_status(snapshot, "ManagedDevices"),
        "Intune policies": _source_status(snapshot, "Intune"),
        "Teams": _source_status(snapshot, "Teams"),
        "SharePoint": _source_status(snapshot, "SharePoint"),
        "Exchange": _source_status(snapshot, "Exchange"),
        "Azure": _source_status(snapshot, "Azure"),
    }


def _record_count(path: Path) -> int:
    with path.open(encoding="utf-8", newline="") as handle:
        return max(0, sum(1 for _ in csv.DictReader(handle)))


def _markdown_text(value: object) -> str:
    text = str(value).replace("\r", " ").replace("\n", " ")
    return (
        text.replace("\\", "\\\\")
        .replace("|", r"\|")
        .replace("[", r"\[")
        .replace("]", r"\]")
        .replace("`", "&#96;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _observation_summary(area: str, value: object) -> str:
    if not isinstance(value, dict):
        return "Not collected" if value is None else str(value)

    labels = {
        "Organization": (
            ("Name", "Organization"),
            ("PrimaryDomain", "Primary domain"),
            ("VerifiedDomainCount", "Verified domains"),
        ),
        "Licensing": (
            ("SubscribedSkuCount", "Subscribed SKUs"),
            ("LicensedUserCount", "Licensed users"),
            ("UnlicensedUserCount", "Unlicensed users"),
        ),
        "Identity": (
            ("UserCount", "Directory users"),
            ("EnabledMemberCount", "Enabled members"),
            ("EnabledGuestCount", "Enabled guests"),
            ("DisabledAccountCount", "Disabled accounts"),
        ),
        "Conditional Access": (
            ("EnabledPolicyCount", "Enabled policies"),
            ("ReportOnlyPolicyCount", "Report-only policies"),
            ("DisabledPolicyCount", "Disabled policies"),
        ),
        "MFA registration": (
            ("RegisteredCount", "Registered"),
            ("CapableCount", "MFA capable"),
            ("UnregisteredCount", "Not registered"),
            ("StatusUnknownCount", "Status unknown"),
        ),
        "Endpoint management": (
            ("DeviceCount", "Managed devices"),
            ("NoncompliantDeviceCount", "Noncompliant"),
            ("EncryptedDeviceCount", "Encrypted"),
            ("CompliancePolicyCount", "Intune compliance policies"),
        ),
        "Directory roles": (("RoleAssignmentCount", "Direct assignments"),),
        "Teams": (
            ("TeamCount", "Teams"),
            ("PublicTeamCount", "Public"),
            ("PrivateTeamCount", "Private"),
            ("OtherVisibilityTeamCount", "Other visibility"),
        ),
        "SharePoint": (
            ("TotalSiteCount", "Total sites"),
            ("SiteCount", "SharePoint sites"),
            ("OneDriveSiteCount", "OneDrive sites"),
        ),
        "Exchange": (
            ("UserMailboxCount", "User mailboxes"),
            ("SharedMailboxCount", "Shared mailboxes"),
            ("ResourceMailboxCount", "Resource mailboxes"),
        ),
        "Secure Score": (
            ("CurrentScore", "Current score"),
            ("MaximumScore", "Maximum score"),
            ("CapturedAtUtc", "Captured"),
        ),
    }
    parts = [
        f"{label}: {value[key]}"
        for key, label in labels.get(area, ())
        if value.get(key) is not None
    ]
    return "; ".join(parts) or "No aggregate details reported"


def _write_aggregate_csvs(snapshot: dict, evidence_dir: Path) -> list[dict]:
    discovery = snapshot["Discovery"]
    tenant = discovery["Tenant"]
    licenses = discovery["Licensing"]
    domain_details = tenant.get("DomainDetails")
    if tenant["Status"] != "Available":
        domain_rows = []
    elif isinstance(domain_details, list):
        domain_rows = [
            {
                "Domain": item.get("Name"),
                "IsVerified": item.get("IsVerified"),
                "IsDefault": item.get("IsDefault"),
            }
            for item in domain_details
        ]
    else:
        domains = tenant.get("VerifiedDomains", [])
        default_domain = tenant.get("DefaultDomain")
        default_domain_known = isinstance(default_domain, str) and bool(default_domain)
        domain_rows = [
            {
                "Domain": domain,
                "IsVerified": True,
                "IsDefault": domain == default_domain if default_domain_known else None,
            }
            for domain in domains
        ]

    outputs: list[tuple[str, str, list[str], list[dict]]] = [
        (
            "verified-domains.csv",
            "Organization",
            ["Domain", "IsVerified", "IsDefault"],
            domain_rows,
        ),
        (
            "license-summary.csv",
            "Licensing",
            [
                "SkuPartNumber", "SkuId", "AssignedUnits", "ConsumedUnits",
                "EnabledUnits", "AvailableUnits", "SuspendedUnits",
                "AssignedUserCount", "CapabilityStatus",
            ],
            [
                {
                    "SkuPartNumber": item.get("SkuPartNumber"),
                    "SkuId": item.get("SkuId"),
                    "AssignedUnits": item.get("Assigned"),
                    "ConsumedUnits": item.get("ConsumedUnits", item.get("Assigned")),
                    "EnabledUnits": item.get("EnabledUnits"),
                    "AvailableUnits": item.get("Available"),
                    "SuspendedUnits": item.get("SuspendedUnits"),
                    "AssignedUserCount": item.get("AssignedUserCount"),
                    "CapabilityStatus": item.get("CapabilityStatus"),
                }
                for item in licenses.get("Items", [])
                if licenses["Status"] == "Available"
            ],
        ),
        (
            "user-summary.csv",
            "UserInventory",
            ["UserType", "AccountEnabled", "UserCount"],
            [
                {
                    "UserType": item["UserType"],
                    "AccountEnabled": item["AccountEnabled"],
                    "UserCount": item["Count"],
                }
                for item in snapshot.get("UserTypeStatusCounts", [])
                if snapshot.get("Status") != "Unavailable"
            ],
        ),
        (
            "role-summary.csv",
            "Directory roles",
            ["RoleName", "UserAssignments", "GroupAssignments", "TotalAssignments"],
            [
                {
                    "RoleName": item["Name"],
                    "UserAssignments": item["UserAssignments"],
                    "GroupAssignments": item["GroupAssignments"],
                    "TotalAssignments": item["UserAssignments"] + item["GroupAssignments"],
                }
                for item in discovery["DirectoryRoles"].get("Items", [])
                if discovery["DirectoryRoles"]["Status"] == "Available"
            ],
        ),
        (
            "conditional-access-summary.csv",
            "Conditional Access",
            ["PolicyState", "PolicyCount"],
            [
                {"PolicyState": "Enabled", "PolicyCount": snapshot.get("ConditionalAccess", {}).get("EnabledPolicyCount")},
                {"PolicyState": "ReportOnly", "PolicyCount": snapshot.get("ConditionalAccess", {}).get("ReportOnlyPolicyCount")},
                {"PolicyState": "Disabled", "PolicyCount": snapshot.get("ConditionalAccess", {}).get("DisabledPolicyCount")},
            ]
            if _source_status(snapshot, "ConditionalAccess") == "Available"
            else [],
        ),
        (
            "mfa-registration-summary.csv",
            "MFA registration",
            ["Measure", "Count", "Status"],
            [
                {
                    "Measure": "Enabled member users",
                    "Count": snapshot.get("EnabledMemberCount"),
                    "Status": snapshot.get("RegistrationDetailsStatus", "Unavailable"),
                },
                {
                    "Measure": "MFA registered",
                    "Count": snapshot.get("MfaRegisteredCount"),
                    "Status": snapshot.get("RegistrationDetailsStatus", "Unavailable"),
                },
                {
                    "Measure": "MFA capable",
                    "Count": snapshot.get("MfaCapableCount"),
                    "Status": snapshot.get("RegistrationDetailsStatus", "Unavailable"),
                },
                {
                    "Measure": "MFA not registered",
                    "Count": snapshot.get("MfaUnregisteredCount"),
                    "Status": snapshot.get("RegistrationDetailsStatus", "Unavailable"),
                },
                {
                    "Measure": "Registration status unknown",
                    "Count": snapshot.get("RegistrationDetailsUnavailableCount"),
                    "Status": snapshot.get("RegistrationDetailsStatus", "Unavailable"),
                },
            ],
        ),
        (
            "device-summary.csv",
            "Managed devices",
            ["OperatingSystem", "ComplianceState", "DeviceCount"],
            [
                {
                    "OperatingSystem": item["OperatingSystem"],
                    "ComplianceState": item["ComplianceState"],
                    "DeviceCount": item["Count"],
                }
                for item in snapshot.get("ManagedDevices", {}).get(
                    "OperatingSystemComplianceCounts", []
                )
                if snapshot.get("ManagedDevices", {}).get("Status") == "Available"
            ],
        ),
    ]

    files = []
    for filename, source, fields, rows in outputs:
        path = evidence_dir / filename
        _write_csv(path, fields, rows)
        status = _source_status(snapshot, source)
        files.append(
            {
                "Name": filename,
                "Type": "Aggregate CSV",
                "Source": source,
                "Status": status,
                "RecordCount": _record_count(path),
            }
        )
    return files


def _write_tenant_summary(snapshot: dict, evidence_dir: Path) -> dict:
    discovery = snapshot["Discovery"]
    summary = {
        "SchemaVersion": 1,
        "TenantId": snapshot["TenantId"],
        "TenantName": discovery["Tenant"].get("DisplayName"),
        "PrimaryDomain": discovery["Tenant"].get("PrimaryDomain"),
        "DefaultDomain": discovery["Tenant"].get("DefaultDomain"),
        "Domains": discovery["Tenant"].get("DomainDetails"),
        "Discovery": discovery,
        "CollectedAtUtc": snapshot["GeneratedAtUtc"],
        "UserCount": snapshot.get("UserCount"),
        "EnabledMemberCount": snapshot.get("EnabledMemberCount"),
        "EnabledGuestCount": snapshot.get("EnabledGuestCount"),
        "DisabledAccountCount": snapshot.get("DisabledAccountCount"),
        "LicensedUserCount": snapshot.get("LicensedUserCount"),
        "UnlicensedUserCount": snapshot.get("UnlicensedUserCount"),
        "UserTypeStatusCounts": snapshot.get("UserTypeStatusCounts", []),
        "ConditionalAccess": snapshot.get("ConditionalAccess"),
        "MfaRegistration": {
            "Status": snapshot.get("RegistrationDetailsStatus", "Unavailable"),
            "RegisteredCount": snapshot.get("MfaRegisteredCount"),
            "CapableCount": snapshot.get("MfaCapableCount"),
            "UnregisteredCount": snapshot.get("MfaUnregisteredCount"),
            "StatusUnknownCount": snapshot.get("RegistrationDetailsUnavailableCount"),
        },
        "ManagedDevices": snapshot.get("ManagedDevices"),
        "SecureScore": snapshot.get("SecureScore"),
        "SourceStatuses": _source_statuses(snapshot),
    }
    path = evidence_dir / "tenant-summary.json"
    path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {
        "Name": path.name,
        "Type": "Aggregate JSON",
        "Source": "Tenant snapshot",
        "Status": "Available",
        "RecordCount": 1,
    }


def _observations(snapshot: dict) -> list[dict]:
    discovery = snapshot["Discovery"]
    tenant = discovery["Tenant"]
    observations = []
    domain_summary = snapshot.get("Domains", {})
    if not isinstance(domain_summary, dict):
        domain_summary = {}
    if domain_summary.get("Status") == "Available":
        verified_domain_count = domain_summary.get("VerifiedDomainCount")
    elif isinstance(tenant.get("DomainDetails"), list):
        verified_domain_count = sum(
            item.get("IsVerified") is True for item in tenant["DomainDetails"]
        )
    else:
        verified_domain_count = len(tenant.get("VerifiedDomains", []))

    def add(area: str, value: object, status: str, evidence: str, prompt: str) -> None:
        observations.append(
            {
                "Area": area,
                "ObservedValue": value if status == "Available" else None,
                "Summary": _observation_summary(
                    area, value if status == "Available" else None
                ),
                "Status": status,
                "Evidence": evidence,
                "ValidationPrompt": prompt,
            }
        )

    add(
        "Organization",
        {
            "Name": tenant.get("DisplayName"),
            "PrimaryDomain": tenant.get("PrimaryDomain"),
            "VerifiedDomainCount": verified_domain_count,
        },
        tenant["Status"],
        "tenant-snapshot.json",
        "Confirm the organization and domains are in scope.",
    )
    add(
        "Licensing",
        {
            "SubscribedSkuCount": len(discovery["Licensing"].get("Items", [])),
            "LicensedUserCount": snapshot.get("LicensedUserCount"),
            "UnlicensedUserCount": snapshot.get("UnlicensedUserCount"),
        },
        discovery["Licensing"]["Status"],
        "license-summary.csv",
        "Confirm subscriptions and assigned licenses match the approved scope.",
    )
    add(
        "Identity",
        {
            "UserCount": snapshot.get("UserCount"),
            "EnabledMemberCount": snapshot.get("EnabledMemberCount"),
            "EnabledGuestCount": snapshot.get("EnabledGuestCount"),
            "DisabledAccountCount": snapshot.get("DisabledAccountCount"),
        },
        _source_status(snapshot, "UserInventory"),
        "user-summary.csv",
        "Validate account lifecycle, guest access, and intended account exclusions.",
    )
    add(
        "Conditional Access",
        snapshot.get("ConditionalAccess"),
        _source_status(snapshot, "ConditionalAccess"),
        "conditional-access-summary.csv",
        "Review policy scope, exclusions, report-only policies, and effectiveness.",
    )
    add(
        "MFA registration",
        {
            "RegisteredCount": snapshot.get("MfaRegisteredCount"),
            "CapableCount": snapshot.get("MfaCapableCount"),
            "UnregisteredCount": snapshot.get("MfaUnregisteredCount"),
            "StatusUnknownCount": snapshot.get("RegistrationDetailsUnavailableCount"),
        },
        _source_status(snapshot, "MfaRegistration"),
        "mfa-registration-summary.csv",
        "Validate registration coverage, exceptions, and remediation with the identity owner.",
    )
    devices = snapshot.get("ManagedDevices", {})
    add(
        "Endpoint management",
        {
            "DeviceCount": devices.get("DeviceRecordCount"),
            "NoncompliantDeviceCount": devices.get("NoncompliantDeviceCount"),
            "EncryptedDeviceCount": devices.get("EncryptedDeviceCount"),
            "CompliancePolicyCount": discovery["Intune"].get("CompliancePolicyCount"),
        },
        devices.get("Status", "Unavailable")
        if discovery["Intune"]["Status"] == "Available"
        else "Unavailable",
        "device-summary.csv",
        "Confirm device scope, compliance policy intent, and encryption requirements.",
    )
    add(
        "Directory roles",
        {"RoleAssignmentCount": sum(
            item.get("UserAssignments", 0) + item.get("GroupAssignments", 0)
            for item in discovery["DirectoryRoles"].get("Items", [])
        )},
        discovery["DirectoryRoles"]["Status"],
        "role-summary.csv",
        "Review privileged-role assignments and approved administrative access.",
    )
    for area, section_name, fields, evidence, prompt in (
        (
            "Teams",
            "Teams",
            ("TeamCount", "PublicTeamCount", "PrivateTeamCount", "OtherVisibilityTeamCount"),
            "tenant-snapshot.json",
            "Confirm ownership, guest access, and governance settings.",
        ),
        (
            "SharePoint",
            "SharePoint",
            ("TotalSiteCount", "SiteCount", "OneDriveSiteCount"),
            "tenant-snapshot.json",
            "Validate site scope, sharing controls, and ownership.",
        ),
        (
            "Exchange",
            "Exchange",
            ("UserMailboxCount", "SharedMailboxCount", "ResourceMailboxCount"),
            "tenant-snapshot.json",
            "Validate mail-flow, domain authentication, and mailbox governance.",
        ),
        (
            "Secure Score",
            "SecureScore",
            ("CurrentScore", "MaximumScore", "CapturedAtUtc"),
            "tenant-snapshot.json",
            "Use the score as context only; validate recommendations and applicability.",
        ),
    ):
        source = snapshot.get(section_name, discovery.get(section_name, {}))
        add(
            area,
            {field: source.get(field) for field in fields},
            source.get("Status", "Unavailable"),
            evidence,
            prompt,
        )
    return observations


def _potential_gaps(snapshot: dict) -> list[dict]:
    candidates = []
    conditional_access = snapshot.get("ConditionalAccess", {})
    if (
        _source_status(snapshot, "ConditionalAccess") == "Available"
        and conditional_access.get("EnabledPolicyCount") == 0
    ):
        candidates.append(
            {
                "Area": "Conditional Access",
                "Observation": "No enabled Conditional Access policies were counted.",
                "ReviewPrompt": "Confirm whether required protections are provided by another approved control or whether a policy gap exists.",
                "Evidence": "conditional-access-summary.csv",
            }
        )
    if (
        _source_status(snapshot, "MfaRegistration") == "Available"
        and (snapshot.get("MfaUnregisteredCount") or 0) > 0
    ):
        candidates.append(
            {
                "Area": "MFA",
                "Observation": f"{snapshot['MfaUnregisteredCount']} enabled member accounts were reported as not registered for MFA.",
                "ReviewPrompt": "Validate exclusions, account purpose, and remediation with the identity owner.",
                "Evidence": "mfa-registration-summary.csv",
            }
        )
    devices = snapshot.get("ManagedDevices", {})
    if (
        devices.get("Status") == "Available"
        and (devices.get("NoncompliantDeviceCount") or 0) > 0
    ):
        candidates.append(
            {
                "Area": "Intune",
                "Observation": f"{devices['NoncompliantDeviceCount']} managed devices were reported as noncompliant.",
                "ReviewPrompt": "Validate device scope, last check-in, policy intent, and remediation status.",
                "Evidence": "device-summary.csv",
            }
        )
    intune = snapshot["Discovery"]["Intune"]
    if intune.get("Status") == "Available" and intune.get("CompliancePolicyCount") == 0:
        candidates.append(
            {
                "Area": "Intune",
                "Observation": "No Intune compliance policies were discovered.",
                "ReviewPrompt": "Confirm Intune is in scope and whether compliance is managed by another approved control.",
                "Evidence": "intune-compliance-policies.json",
            }
        )
    return candidates


def _write_assessment_review(
    snapshot: dict, evidence_dir: Path, tenant_key: str, manifest: dict
) -> tuple[dict, str]:
    limitations = [
        {"Source": name, "Status": status}
        for name, status in _source_statuses(snapshot).items()
        if status != "Available"
    ]
    policy_status = manifest.get("PolicyExportsStatus", "Not recorded")
    if policy_status != "Available":
        limitations.append({"Source": "Policy/configuration exports", "Status": policy_status})
    detail_status = manifest.get("DetailedExportsStatus", "Not requested")
    if manifest.get("IncludeDetailedData") and detail_status != "Available":
        limitations.append({"Source": "Detailed identifier exports", "Status": detail_status})
    review = {
        "SchemaVersion": 1,
        "TenantId": snapshot["TenantId"],
        "TenantKey": tenant_key,
        "CollectedAtUtc": snapshot["GeneratedAtUtc"],
        "Observations": _observations(snapshot),
        "PotentialGapsToValidate": _potential_gaps(snapshot),
        "DataLimitations": limitations,
        "ReviewNotice": (
            "Generated inventory is evidence for assessor review, not a compliance determination. "
            "It does not set gap status, priority, owner, accepted risk, or remediation."
        ),
    }
    json_path = evidence_dir / "assessment-refresh.json"
    json_path.write_text(json.dumps(review, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = [
        "# Current-State and Gap Review Draft",
        "",
        "> The managed assessment evidence section is refreshed automatically from aggregate tenant discovery. Potential gaps are prompts for validation, not findings or compliance determinations.",
        "",
        f"- **Tenant:** {_markdown_text(snapshot['Discovery']['Tenant'].get('DisplayName') or 'Unknown')}",
        f"- **Tenant ID:** `{snapshot['TenantId']}`",
        f"- **Captured:** {snapshot['GeneratedAtUtc']}",
        "",
        "## Current-State Observations",
        "",
        "| Area | Observed state | Collection status | Evidence | Validation prompt |",
        "|------|----------------|-------------------|----------|-------------------|",
    ]
    for item in review["Observations"]:
        value = item["Summary"] if item["Status"] == "Available" else "Not collected"
        lines.append(
            f"| {_markdown_text(item['Area'])} | {_markdown_text(value)} | "
            f"{_markdown_text(item['Status'])} | {_markdown_text(item['Evidence'])} | "
            f"{_markdown_text(item['ValidationPrompt'])} |"
        )
    lines.extend(["", "## Potential Gaps to Validate", ""])
    if review["PotentialGapsToValidate"]:
        lines.extend(
            [
                "| Area | Discovery observation | Review prompt | Evidence |",
                "|------|------------------------|---------------|----------|",
            ]
        )
        for item in review["PotentialGapsToValidate"]:
            lines.append(
                f"| {_markdown_text(item['Area'])} | {_markdown_text(item['Observation'])} | "
                f"{_markdown_text(item['ReviewPrompt'])} | {_markdown_text(item['Evidence'])} |"
            )
    else:
        lines.append("No rule-based review prompts were triggered by the available aggregate counts.")
    lines.extend(["", "## Data Limitations", ""])
    if review["DataLimitations"]:
        lines.extend(["| Source | Status |", "|--------|--------|"])
        lines.extend(
            f"| {_markdown_text(item['Source'])} | {_markdown_text(item['Status'])} |"
            for item in review["DataLimitations"]
        )
    else:
        lines.append("No unavailable sources were reported.")
    lines.extend(
        [
            "",
            review["ReviewNotice"],
            "",
            "The tenant assessment's managed Discovery Evidence Review section was automatically refreshed. Validate the observations and prompts before recording gap status, priority, ownership, or remediation.",
            "",
        ]
    )
    markdown_path = evidence_dir / "assessment-refresh-review.md"
    markdown_path.write_text("\n".join(lines), encoding="utf-8")
    return review, markdown_path.name


def generate_assessment_review(
    snapshot: dict,
    evidence_dir: Path,
    tenant_key: str,
    tenant_name: str | None = None,
    primary_domain: str | None = None,
    policy_exports_status: str = "Not collected in this run",
) -> Path:
    review_snapshot = dict(snapshot)
    if not isinstance(review_snapshot.get("Discovery"), dict):
        unavailable_reason = "This collection did not include the full discovery inventory."

        def unavailable_section() -> dict:
            return {"Status": "Unavailable", "FailureReason": unavailable_reason}

        tenant_status = "Available" if tenant_name or primary_domain else "Unavailable"
        tenant = {
            "Status": tenant_status,
            "DisplayName": tenant_name,
            "TenantId": review_snapshot.get("TenantId"),
            "PrimaryDomain": primary_domain,
            "DefaultDomain": None,
            "VerifiedDomains": [],
            "DomainDetails": [],
            "FailureReason": None if tenant_status == "Available" else unavailable_reason,
        }
        review_snapshot["Discovery"] = {
            "SchemaVersion": 1,
            "TenantId": review_snapshot.get("TenantId"),
            "GeneratedAtUtc": review_snapshot.get("GeneratedAtUtc"),
            "Tenant": tenant,
            "Licensing": {**unavailable_section(), "Items": []},
            "DirectoryRoles": {**unavailable_section(), "Items": []},
            "Intune": unavailable_section(),
            "Teams": unavailable_section(),
            "SharePoint": unavailable_section(),
            "Exchange": unavailable_section(),
            "Azure": unavailable_section(),
        }
    evidence_dir.mkdir(parents=True, exist_ok=True)
    _, _ = _write_assessment_review(
        review_snapshot,
        evidence_dir,
        tenant_key,
        {
            "PolicyExportsStatus": policy_exports_status,
            "DetailedExportsStatus": "Not requested",
            "IncludeDetailedData": False,
        },
    )
    return evidence_dir / "assessment-refresh.json"


def _write_profile_draft(snapshot: dict, evidence_dir: Path, evidence_link: str | None) -> None:
    discovery = snapshot["Discovery"]
    tenant = discovery["Tenant"]
    lines = [
        "# Tenant Discovery Profile Draft",
        "",
        "> Generated from read-only aggregate evidence. Validate collection status, findings, and business context before approval.",
        "",
        "## Tenant Overview",
        "",
        "| Measure | Observed value | Status |",
        "|---------|----------------|--------|",
        f"| Organization | {_markdown_text(tenant.get('DisplayName') or 'Unknown')} | {tenant['Status']} |",
        f"| Primary domain | {_markdown_text(tenant.get('PrimaryDomain') or 'Unknown')} | {tenant['Status']} |",
        f"| Verified domains | {_markdown_text(', '.join(tenant.get('VerifiedDomains', [])) or 'Unknown')} | {tenant['Status']} |",
        f"| Total users | {snapshot.get('UserCount', 'Not collected')} | {_source_status(snapshot, 'UserInventory')} |",
        f"| Enabled member users | {snapshot.get('EnabledMemberCount', 'Not collected')} | {_source_status(snapshot, 'UserInventory')} |",
        f"| Licensed users | {snapshot.get('LicensedUserCount', 'Not collected')} | {_source_status(snapshot, 'UserInventory')} |",
        f"| Unlicensed users | {snapshot.get('UnlicensedUserCount', 'Not collected')} | {_source_status(snapshot, 'UserInventory')} |",
        "",
        "## Licensing",
        "",
        "See [license-summary.csv](license-summary.csv) for SKU quantities and assigned-user totals.",
        "",
        "## Identity and Security",
        "",
        f"- Conditional Access policies: {snapshot.get('ConditionalAccess', {}).get('EnabledPolicyCount') if _source_status(snapshot, 'ConditionalAccess') == 'Available' else 'Not collected'} enabled, {snapshot.get('ConditionalAccess', {}).get('ReportOnlyPolicyCount') if _source_status(snapshot, 'ConditionalAccess') == 'Available' else 'Not collected'} report-only, {snapshot.get('ConditionalAccess', {}).get('DisabledPolicyCount') if _source_status(snapshot, 'ConditionalAccess') == 'Available' else 'Not collected'} disabled; status: {_source_status(snapshot, 'ConditionalAccess')}.",
        f"- MFA registration: {snapshot.get('MfaRegisteredCount', 'Not collected')} registered, {snapshot.get('MfaCapableCount', 'Not collected')} capable, {snapshot.get('MfaUnregisteredCount', 'Not collected')} not registered; source status: {_source_status(snapshot, 'MfaRegistration')}.",
        f"- Directory role assignments: see [role-summary.csv](role-summary.csv); source status: {discovery['DirectoryRoles']['Status']}.",
        "",
        "## Endpoint and Collaboration",
        "",
        f"- Managed devices: {snapshot.get('ManagedDevices', {}).get('DeviceRecordCount', 'Not collected')} records; compliant {snapshot.get('ManagedDevices', {}).get('CompliantDeviceCount', 'Not collected')}, noncompliant {snapshot.get('ManagedDevices', {}).get('NoncompliantDeviceCount', 'Not collected')}; status: {_source_status(snapshot, 'ManagedDevices')}.",
        f"- Intune policies: {discovery['Intune'].get('CompliancePolicyCount', 'Not collected')} compliance policies and {discovery['Intune'].get('DeviceConfigurationProfileCount', 'Not collected')} configuration profiles; status: {discovery['Intune']['Status']}.",
        f"- Teams: {snapshot.get('Teams', {}).get('TeamCount', discovery['Teams'].get('TeamCount', 'Not collected'))}; status: {_source_status(snapshot, 'Teams')}.",
        f"- SharePoint sites: {discovery['SharePoint'].get('SiteCount', 'Not collected')}; OneDrive personal sites: {discovery['SharePoint'].get('OneDriveSiteCount', 'Not collected')}; status: {discovery['SharePoint']['Status']}.",
        f"- Exchange user/shared/resource mailboxes: {discovery['Exchange'].get('UserMailboxCount', 'Not collected')}/{discovery['Exchange'].get('SharedMailboxCount', 'Not collected')}/{discovery['Exchange'].get('ResourceMailboxCount', 'Not collected')}; status: {discovery['Exchange']['Status']}.",
        "",
        "## Aggregate Evidence Files",
        "",
        "- [tenant-summary.json](tenant-summary.json)",
        "- [verified-domains.csv](verified-domains.csv)",
        "- [license-summary.csv](license-summary.csv)",
        "- [user-summary.csv](user-summary.csv)",
        "- [role-summary.csv](role-summary.csv)",
        "- [conditional-access-summary.csv](conditional-access-summary.csv)",
        "- [mfa-registration-summary.csv](mfa-registration-summary.csv)",
        "- [device-summary.csv](device-summary.csv)",
        "- [assessment-refresh-review.md](assessment-refresh-review.md)",
        "",
        f"- **Tenant ID:** `{snapshot['TenantId']}`",
        f"- **Captured:** {snapshot['GeneratedAtUtc']}",
    ]
    if evidence_link:
        lines.append(f"- **Collection summary:** [{evidence_link.rsplit('/', 1)[-1]}]({evidence_link})")
    lines.extend(
        [
            "",
            "Unavailable data is unknown, not zero. Inventory counts and policy presence do not establish control effectiveness or compliance.",
            "",
        ]
    )
    (evidence_dir / "tenant-profile-draft.md").write_text("\n".join(lines), encoding="utf-8")


def _write_collection_summary(
    snapshot: dict, manifest: dict, evidence_dir: Path, evidence_files: list[dict]
) -> None:
    discovery = snapshot["Discovery"]
    tenant = discovery["Tenant"]
    lines = [
        "# Tenant Discovery Collection",
        "",
        "| Item | Value |",
        "|------|-------|",
        f"| Organization | {_markdown_text(tenant.get('DisplayName') or 'Unknown')} |",
        f"| Tenant ID | `{snapshot['TenantId']}` |",
        f"| Workspace | {manifest.get('TenantKey', 'Unknown')} |",
        f"| Captured | {snapshot['GeneratedAtUtc']} |",
        f"| Policy/config exports | {manifest.get('PolicyExportsStatus', 'Not recorded')} |",
        f"| Detailed identifier exports | {manifest.get('DetailedExportsStatus', 'Not requested')} |",
        "",
        "## Source Status",
        "",
        "| Source | Status |",
        "|--------|--------|",
    ]
    for source, status in _source_statuses(snapshot).items():
        lines.append(f"| {source} | {status} |")
    lines.extend(
        [
            "",
            "## Evidence Files",
            "",
            "| File | Type | Source | Status | Records |",
            "|------|------|--------|--------|---------|",
        ]
    )
    for item in evidence_files:
        lines.append(
            f"| [{item['Name']}]({item['Name']}) | {item['Type']} | {item['Source']} | {item['Status']} | {item['RecordCount']} |"
        )
    lines.extend(
        [
            "",
            "Review collection-manifest.json and verify source permissions before using this evidence. Unavailable data is unknown, not zero. Aggregate reports omit user, device, and group identifiers; detailed exports are opt-in.",
            "",
        ]
    )
    (evidence_dir / "collection-summary.md").write_text("\n".join(lines), encoding="utf-8")


def generate_discovery_reports(
    snapshot: dict, evidence_dir: Path, manifest_path: Path, tenant_key: str, evidence_link: str | None
) -> None:
    conflicts = sorted(name for name in GENERATED_REPORTS if (evidence_dir / name).exists())
    if conflicts:
        raise FileExistsError(
            f"Refusing to overwrite existing discovery reports: {', '.join(conflicts)}"
        )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    evidence_files = _write_aggregate_csvs(snapshot, evidence_dir)
    evidence_files.append(_write_tenant_summary(snapshot, evidence_dir))

    policy_status = manifest.get("PolicyExportsStatus", "Not recorded")
    for filename in sorted(POLICY_EXPORTS):
        exists = (evidence_dir / filename).is_file()
        evidence_files.append(
            {
                "Name": filename,
                "Type": "Policy/config JSON",
                "Source": "Microsoft Graph",
                "Status": "Available" if exists else ("Unavailable" if policy_status != "Not recorded" else "Not recorded"),
                "RecordCount": 1 if exists else 0,
            }
        )

    if manifest.get("IncludeDetailedData"):
        detail_status = manifest.get("DetailedExportsStatus", "Unavailable")
        for filename in sorted(DETAILED_EXPORTS):
            exists = (evidence_dir / filename).is_file()
            evidence_files.append(
                {
                    "Name": filename,
                    "Type": "Detailed JSON",
                    "Source": "Microsoft Graph",
                    "Status": "Available" if exists else ("Unavailable" if detail_status != "Not requested" else "Not requested"),
                    "RecordCount": 1 if exists else 0,
                }
            )

    _write_profile_draft(snapshot, evidence_dir, evidence_link)
    review, review_markdown =     _write_assessment_review(snapshot, evidence_dir, tenant_key, manifest)
    evidence_files.extend(
        [
            {
                "Name": "tenant-snapshot.json",
                "Type": "Aggregate snapshot",
                "Source": "Microsoft Graph",
                "Status": "Available",
                "RecordCount": 1,
            },
            {
                "Name": "collection-manifest.json",
                "Type": "Manifest",
                "Source": "Discovery collector",
                "Status": "Available",
                "RecordCount": 1,
            },
            {
                "Name": "collection-summary.md",
                "Type": "Collection report",
                "Source": "Aggregate evidence",
                "Status": "Available",
                "RecordCount": 1,
            },
            {
                "Name": "tenant-profile-draft.md",
                "Type": "Review draft",
                "Source": "Aggregate evidence",
                "Status": "Available",
                "RecordCount": 1,
            },
            {
                "Name": review_markdown,
                "Type": "Review draft",
                "Source": "Aggregate evidence",
                "Status": "Available",
                "RecordCount": 1,
            },
            {
                "Name": "assessment-refresh.json",
                "Type": "Review data",
                "Source": "Aggregate evidence",
                "Status": "Available",
                "RecordCount": 1,
            },
        ]
    )
    manifest["EvidenceFiles"] = evidence_files
    manifest["AssessmentRefreshStatus"] = "Review only; explicit approval required to apply"
    manifest["AssessmentRefreshFile"] = "assessment-refresh-review.md"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    _write_collection_summary(snapshot, manifest, evidence_dir, evidence_files)
