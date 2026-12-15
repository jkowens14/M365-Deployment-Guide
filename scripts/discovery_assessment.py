"""Populate tenant-scoped discovery documents from aggregate inventory."""

from __future__ import annotations

from pathlib import Path
import re

DISCOVERY_START = "<!-- DISCOVERY-AUTO:START -->"
DISCOVERY_END = "<!-- DISCOVERY-AUTO:END -->"
FIELD_START = "<!-- DISCOVERY-FIELD:START -->"
FIELD_END = "<!-- DISCOVERY-FIELD:END -->"
DISCOVERY_TEMPLATE_DIR = Path("Brownfield/Discovery")

def validate_discovery_snapshot(discovery: object, snapshot_path: Path) -> None:
    if not isinstance(discovery, dict) or discovery.get("SchemaVersion") != 1:
        raise ValueError(f"Invalid discovery snapshot: {snapshot_path}")
    if not isinstance(discovery.get("TenantId"), str) or not discovery["TenantId"]:
        raise ValueError(f"Invalid discovery TenantId: {snapshot_path}")
    if not isinstance(discovery.get("GeneratedAtUtc"), str):
        raise ValueError(f"Invalid discovery GeneratedAtUtc: {snapshot_path}")

    def section(name: str) -> dict:
        value = discovery.get(name)
        if not isinstance(value, dict):
            raise ValueError(f"Invalid discovery {name} section: {snapshot_path}")
        if value.get("Status") == "Unavailable":
            if not isinstance(value.get("FailureReason"), str) or not value["FailureReason"].strip():
                raise ValueError(f"Invalid discovery {name} failure reason: {snapshot_path}")
        elif value.get("Status") != "Available":
            raise ValueError(f"Invalid discovery {name} status: {snapshot_path}")
        return value

    def count(value: dict, key: str, label: str) -> None:
        item = value.get(key)
        if isinstance(item, bool) or not isinstance(item, int) or item < 0:
            raise ValueError(f"Invalid discovery {label}.{key}: {snapshot_path}")

    tenant = section("Tenant")
    if tenant["Status"] == "Available":
        if not isinstance(tenant.get("TenantId"), str) or not tenant["TenantId"]:
            raise ValueError(f"Invalid discovery organization details: {snapshot_path}")
        domains = tenant.get("VerifiedDomains")
        if not isinstance(domains, list) or not all(isinstance(value, str) for value in domains):
            raise ValueError(f"Invalid discovery verified domains: {snapshot_path}")
        domain_details = tenant.get("DomainDetails")
        if domain_details is not None and (
            not isinstance(domain_details, list)
            or any(
                not isinstance(item, dict)
                or not isinstance(item.get("Name"), str)
                or any(
                    item.get(field) is not None and not isinstance(item.get(field), bool)
                    for field in ("IsVerified", "IsDefault")
                )
                for item in domain_details
            )
        ):
            raise ValueError(f"Invalid discovery domain details: {snapshot_path}")

    licensing = section("Licensing")
    if licensing["Status"] == "Available":
        items = licensing.get("Items")
        if not isinstance(items, list):
            raise ValueError(f"Invalid discovery license items: {snapshot_path}")
        for item in items:
            if not isinstance(item, dict) or not isinstance(item.get("SkuPartNumber"), str):
                raise ValueError(f"Invalid discovery license item: {snapshot_path}")
            count(item, "Assigned", "Licensing")
            count(item, "Available", "Licensing")

    roles = section("DirectoryRoles")
    if roles["Status"] == "Available":
        items = roles.get("Items")
        if not isinstance(items, list):
            raise ValueError(f"Invalid discovery directory role items: {snapshot_path}")
        for item in items:
            if not isinstance(item, dict) or not isinstance(item.get("Name"), str):
                raise ValueError(f"Invalid discovery directory role: {snapshot_path}")
            count(item, "UserAssignments", "DirectoryRoles")
            count(item, "GroupAssignments", "DirectoryRoles")

    intune = section("Intune")
    if intune["Status"] == "Available":
        count(intune, "CompliancePolicyCount", "Intune")
        count(intune, "DeviceConfigurationProfileCount", "Intune")

    teams = section("Teams")
    if teams["Status"] == "Available":
        for field in ("TeamCount", "PublicTeamCount", "PrivateTeamCount", "OtherVisibilityTeamCount"):
            count(teams, field, "Teams")
        if (
            teams["PublicTeamCount"]
            + teams["PrivateTeamCount"]
            + teams["OtherVisibilityTeamCount"]
            != teams["TeamCount"]
        ):
            raise ValueError(f"Inconsistent discovery Teams counts: {snapshot_path}")

    sharepoint = section("SharePoint")
    if sharepoint["Status"] == "Available":
        count(sharepoint, "TotalSiteCount", "SharePoint")
        count(sharepoint, "SiteCount", "SharePoint")
        count(sharepoint, "OneDriveSiteCount", "SharePoint")
        count(sharepoint, "UnclassifiedSiteCount", "SharePoint")
        if (
            sharepoint["SiteCount"]
            + sharepoint["OneDriveSiteCount"]
            + sharepoint["UnclassifiedSiteCount"]
            != sharepoint["TotalSiteCount"]
        ):
            raise ValueError(f"Inconsistent discovery SharePoint site counts: {snapshot_path}")

    exchange = section("Exchange")
    if exchange["Status"] == "Available":
        for field in ("UserMailboxCount", "SharedMailboxCount", "ResourceMailboxCount"):
            count(exchange, field, "Exchange")

    azure = section("Azure")
    if azure["Status"] == "Available":
        count(azure, "SubscriptionCount", "Azure")
        count(azure, "ResourceCount", "Azure")
        resource_types = azure.get("ResourceTypeCounts")
        if not isinstance(resource_types, list):
            raise ValueError(f"Invalid discovery Azure resource types: {snapshot_path}")
        for item in resource_types:
            if not isinstance(item, dict) or not isinstance(item.get("ResourceType"), str):
                raise ValueError(f"Invalid discovery Azure resource type: {snapshot_path}")
            count(item, "Count", "Azure")
        if sum(item["Count"] for item in resource_types) != azure["ResourceCount"]:
            raise ValueError(f"Inconsistent discovery Azure resource counts: {snapshot_path}")

def _text(value: object, default: str = "Not collected by this run") -> str:
    if value is None or value == "":
        return default
    return re.sub(r"[\r\n]+", " ", str(value)).replace("|", r"\|").strip()


def _count(section: dict, key: str) -> str:
    value = section.get(key)
    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
        return f"{value:,}"
    return "Not collected"


def _section(snapshot: dict, name: str) -> tuple[dict, str]:
    section = snapshot.get(name)
    if not isinstance(section, dict):
        return {}, "Not collected by this run; check the required connector and permissions."
    if section.get("Status") != "Available":
        reason = section.get("FailureReason")
        return {}, _text(reason, "Not collected by this run; check the required connector and permissions.")
    return section, ""


def _sku_name(value: object) -> str:
    sku = str(value or "")
    known_names = {
        "O365_BUSINESS_PREMIUM": "Office 365 Business Premium (legacy SKU)",
        "SPB": "Microsoft 365 Business Premium",
        "SPE_E3": "Microsoft 365 E3",
        "SPE_E5": "Microsoft 365 E5",
        "ENTERPRISEPACK": "Office 365 E3",
        "ENTERPRISEPREMIUM": "Office 365 E5",
        "M365_F1": "Microsoft 365 F1",
        "M365_F3": "Microsoft 365 F3",
        "TEAMS_ROOMS_PRO": "Microsoft Teams Rooms Pro",
        "MEETING_ROOM": "Microsoft Teams Rooms Basic",
    }
    return known_names.get(sku, sku or "Unknown license SKU")


def _render_for_document(
    filename: str,
    report: dict,
    snapshot: dict | None,
    evidence_link: str | None = None,
) -> list[str]:
    snapshot = snapshot if isinstance(snapshot, dict) else {}
    discovery = snapshot.get("Discovery")
    discovery = discovery if isinstance(discovery, dict) else {}
    context = report.get("TenantContext")
    context = context if isinstance(context, dict) else {}
    captured = discovery.get("GeneratedAtUtc") or snapshot.get("GeneratedAtUtc")
    if not captured:
        captured = report.get("ExecutedAt")
    if captured:
        captured_text = _text(captured)
    else:
        captured_text = "Not collected"
    tenant_id = discovery.get("TenantId") or snapshot.get("TenantId") or ""

    lines = [
        "## Automated Discovery",
        "",
        f"- **Captured:** {captured_text}",
        f"- **Tenant ID:** {_text(tenant_id)}",
    ]
    if evidence_link:
        lines.append(f"- **Evidence package:** [collection summary]({evidence_link})")
    lines.append("")

    def unavailable(reason: str) -> list[str]:
        return [f"- **Inventory status:** {_text(reason)}"]

    if filename == "01-Tenant-Inventory.md":
        tenant, reason = _section(discovery, "Tenant")
        domains = tenant.get("VerifiedDomains")
        lines.extend([
            f"- **Organization:** {_text(tenant.get('DisplayName') or report.get('TenantName'))}",
            f"- **Primary domain:** {_text(context.get('PrimaryDomain') or tenant.get('PrimaryDomain'))}",
            f"- **Verified domains:** {_text(', '.join(map(str, domains)) if isinstance(domains, list) else '')}",
        ])
        if reason:
            lines.append(f"- **Additional organization inventory:** {_text(reason)}")
        inventory_sources = []
        if isinstance(snapshot.get("EnabledMemberCount"), int):
            inventory_sources.append("Entra ID")
        enabled = _count(snapshot, "EnabledMemberCount")
        guests = _count(snapshot, "EnabledGuestCount")
        disabled = _count(snapshot, "DisabledAccountCount")
        lines.extend([
            f"- **Enabled member accounts:** {enabled}",
            f"- **Enabled guest accounts:** {guests}",
            f"- **Disabled accounts:** {disabled}",
        ])
        devices, device_reason = _section(snapshot, "ManagedDevices")
        if device_reason:
            lines.append(f"- **Managed devices:** {_text(device_reason)}")
        else:
            lines.append(f"- **Managed devices:** {_count(devices, 'DeviceRecordCount')}")
            inventory_sources.append("Intune")
            operating_systems = devices.get("OperatingSystemCounts", [])
            if isinstance(operating_systems, list):
                for item in operating_systems:
                    if isinstance(item, dict):
                        lines.append(
                            f"- **{_text(item.get('OperatingSystem'))} devices:** "
                            f"{_count(item, 'Count')}"
                        )
        for section_name, source_name in (
            ("Licensing", "License inventory"),
            ("DirectoryRoles", "Directory role inventory"),
            ("Intune", "Intune policy inventory"),
            ("Teams", "Teams"),
            ("SharePoint", "SharePoint"),
            ("Exchange", "Exchange Online"),
            ("Azure", "Azure"),
        ):
            section, reason = _section(discovery, section_name)
            if not reason and section:
                inventory_sources.append(source_name)
        if _section(snapshot, "SecureScore")[1] == "":
            inventory_sources.append("Secure Score")
        lines.append(
            f"- **Sources with inventory returned:** "
            f"{_text(', '.join(inventory_sources), 'None')}"
        )
        lines.extend([
            "",
            "User, device, and service totals are inventory signals, not proof of license assignment or control effectiveness. Complete the remaining inventory fields manually.",
        ])
    elif filename == "02-Licensing-Assessment.md":
        licenses, reason = _section(discovery, "Licensing")
        if reason:
            lines.extend(unavailable(reason))
        else:
            lines.extend([
                "| License SKU | Assigned | Available | Status |",
                "| --- | ---: | ---: | --- |",
            ])
            for item in licenses.get("Items", []):
                if not isinstance(item, dict):
                    continue
                lines.append(
                    f"| {_text(_sku_name(item.get('SkuPartNumber')))} "
                    f"| {_count(item, 'Assigned')} | {_count(item, 'Available')} "
                    f"| {_text(item.get('CapabilityStatus'))} |"
                )
            if not licenses.get("Items"):
                lines.append("| No subscribed license SKUs returned | 0 | 0 | Available |")
        lines.extend(["", "License quantities are tenant-wide SKU totals; they do not identify which users are over- or underlicensed. Review assignments and service plans manually."])
    elif filename == "03-Identity-Assessment.md":
        roles, reason = _section(discovery, "DirectoryRoles")
        if reason:
            lines.extend(unavailable(reason))
        else:
            lines.extend([
                "Active role assignments (direct users and groups only; service principals, group membership, and PIM-eligible assignments are not included):",
                "",
                "| Role | Direct user assignments | Group assignments |",
                "| --- | ---: | ---: |",
            ])
            for item in roles.get("Items", []):
                if isinstance(item, dict):
                    lines.append(
                        f"| {_text(item.get('Name'))} "
                        f"| {_count(item, 'UserAssignments')} "
                        f"| {_count(item, 'GroupAssignments')} |"
                    )
            if not roles.get("Items"):
                lines.append("| No active role assignments returned | 0 | 0 |")
        registration_status = snapshot.get("RegistrationDetailsStatus")
        if registration_status == "Available":
            unavailable = snapshot.get("RegistrationDetailsUnavailableCount", 0)
            if unavailable == 0:
                enabled = _count(snapshot, "EnabledMemberCount")
                registered = _count(snapshot, "MfaRegisteredCount")
                lines.append(
                    f"- **MFA registration:** {registered} of {enabled} enabled member accounts"
                )
            else:
                lines.append(
                    "- **MFA registration:** Not available for "
                    f"{_count(snapshot, 'RegistrationDetailsUnavailableCount')} enabled member accounts"
                )
        elif registration_status == "Unavailable":
            lines.append(f"- **MFA registration:** {_text(snapshot.get('RegistrationDetailsFailureReason'))}")
        conditional_access = snapshot.get("ConditionalAccess", {})
        if conditional_access.get("Status") == "Unavailable":
            lines.append(
                "- **Conditional Access policy targeting:** "
                f"{_text(conditional_access.get('FailureReason') or 'Not collected')}"
            )
        else:
            targeted = _count(snapshot, "MfaPolicyTargetedMemberCount")
            enabled_members = snapshot.get("EnabledMemberCount")
            targeted_members = snapshot.get("MfaPolicyTargetedMemberCount")
            if (
                isinstance(enabled_members, int)
                and enabled_members > 0
                and isinstance(targeted_members, int)
            ):
                targeted += f" of {_count(snapshot, 'EnabledMemberCount')} enabled members ({targeted_members / enabled_members:.0%})"
            lines.append(f"- **Enabled members targeted by explicit MFA Conditional Access policies:** {targeted}")
        lines.extend(["", "Break-glass account inventory, authentication method suitability, and effective sign-in coverage require manual validation."])
    elif filename == "04-Intune-Assessment.md":
        devices, device_reason = _section(snapshot, "ManagedDevices")
        if device_reason:
            lines.extend(unavailable(device_reason))
        else:
            lines.extend([
                f"- **Managed devices:** {_count(devices, 'DeviceRecordCount')}",
                f"- **Windows devices:** {_count(devices, 'WindowsDeviceRecordCount')}",
                f"- **Compliant devices:** {_count(devices, 'CompliantDeviceCount')}",
                f"- **Non-compliant devices:** {_count(devices, 'NoncompliantDeviceCount')}",
                f"- **Encrypted devices:** {_count(devices, 'EncryptedDeviceCount')}",
            ])
            operating_systems = devices.get("OperatingSystemCounts", [])
            if isinstance(operating_systems, list):
                for item in operating_systems:
                    if isinstance(item, dict):
                        lines.append(
                            f"- **{_text(item.get('OperatingSystem'))} devices:** "
                            f"{_count(item, 'Count')}"
                        )
        policies, reason = _section(discovery, "Intune")
        if reason:
            lines.append(f"- **Policy inventory:** {_text(reason)}")
        else:
            lines.extend([
                f"- **Compliance policies:** {_count(policies, 'CompliancePolicyCount')}",
                f"- **Device configuration profiles:** {_count(policies, 'DeviceConfigurationProfileCount')}",
            ])
        lines.extend(["", "Policy counts do not validate policy configuration, assignment, or device effect. Review Autopilot and security-baseline details manually."])
    elif filename == "05-Security-Assessment.md":
        secure_score, reason = _section(snapshot, "SecureScore")
        if reason:
            lines.append(f"- **Microsoft Secure Score:** {_text(reason)}")
        else:
            lines.append(
                f"- **Microsoft Secure Score:** {_text(secure_score.get('CurrentScore'))} "
                f"of {_text(secure_score.get('MaximumScore'))}"
            )
        policies = snapshot.get("ConditionalAccess")
        if isinstance(policies, dict):
            lines.extend([
                f"- **Enabled Conditional Access policies:** {_count(policies, 'EnabledPolicyCount')}",
                f"- **Report-only Conditional Access policies:** {_count(policies, 'ReportOnlyPolicyCount')}",
                f"- **Disabled Conditional Access policies:** {_count(policies, 'DisabledPolicyCount')}",
            ])
        lines.extend(["", "Secure Score and policy counts are signals only. Review Defender onboarding, protection policies, exposure, and effective Conditional Access behavior manually."])
    elif filename == "06-Exchange-Assessment.md":
        exchange, reason = _section(discovery, "Exchange")
        if reason:
            lines.extend(unavailable(reason))
        else:
            lines.extend([
                f"- **User mailboxes:** {_count(exchange, 'UserMailboxCount')}",
                f"- **Shared mailboxes:** {_count(exchange, 'SharedMailboxCount')}",
                f"- **Resource mailboxes:** {_count(exchange, 'ResourceMailboxCount')}",
            ])
        lines.extend(["", "Mail flow security, connectors, safe links, safe attachments, and anti-phishing policy effectiveness require manual review."])
    elif filename == "07-SharePoint-Assessment.md":
        sites, reason = _section(discovery, "SharePoint")
        if reason:
            lines.extend(unavailable(reason))
        else:
            lines.extend([
                f"- **SharePoint sites:** {_count(sites, 'SiteCount')}",
                f"- **OneDrive personal sites:** {_count(sites, 'OneDriveSiteCount')}",
                f"- **Total site records returned:** {_count(sites, 'TotalSiteCount')}",
            ])
        lines.extend(["", "This aggregate does not include site names, owners, storage, permissions, or activity details. Review governance and site-level details manually."])
    elif filename == "08-Teams-Assessment.md":
        teams, reason = _section(discovery, "Teams")
        if reason:
            lines.extend(unavailable(reason))
        else:
            lines.extend([
                f"- **Teams:** {_count(teams, 'TeamCount')}",
                f"- **Public Teams:** {_count(teams, 'PublicTeamCount')}",
                f"- **Private Teams:** {_count(teams, 'PrivateTeamCount')}",
                f"- **Other visibility:** {_count(teams, 'OtherVisibilityTeamCount')}",
            ])
        lines.extend(["", "Inactive Team counts, naming standards, expiration, and guest/external access policy effect require manual review."])
    elif filename == "09-Azure-Assessment.md":
        azure, reason = _section(discovery, "Azure")
        if reason:
            lines.extend(unavailable(reason))
        else:
            lines.extend([
                f"- **Subscriptions:** {_count(azure, 'SubscriptionCount')}",
                f"- **Resources:** {_count(azure, 'ResourceCount')}",
            ])
            resource_types = azure.get("ResourceTypeCounts", [])
            if isinstance(resource_types, list) and resource_types:
                lines.extend(["", "| Resource type | Count |", "| --- | ---: |"])
                for item in resource_types:
                    if isinstance(item, dict):
                        lines.append(f"| {_text(item.get('ResourceType'))} | {_count(item, 'Count')} |")
        lines.extend(["", "Resource totals do not assess RBAC, PIM, MFA, Defender for Cloud, or cost optimization. Validate these controls and cost reports manually."])
    else:
        raise ValueError(f"Unsupported discovery template: {filename}")

    return lines


def _replace_managed_block(content: str, generated_lines: list[str]) -> str:
    block = "\n".join([DISCOVERY_START, *generated_lines, DISCOVERY_END])
    if DISCOVERY_START in content and DISCOVERY_END in content:
        before, tail = content.split(DISCOVERY_START, 1)
        _, after = tail.split(DISCOVERY_END, 1)
        return before.rstrip() + "\n\n" + block + after
    return content.rstrip() + "\n\n" + block + "\n"


def _template_field_updates(
    filename: str,
    report: dict,
    snapshot: dict,
) -> dict[tuple[str, int], str]:
    updates: dict[tuple[str, int], str] = {}
    if not snapshot:
        return updates

    def set_field(label: str, value: object, column: int = 1) -> None:
        if value is not None:
            updates[(label, column)] = _text(value)

    def set_unavailable(labels: tuple[str, ...], columns: tuple[int, ...] = (1,)) -> None:
        for label in labels:
            for column in columns:
                set_field(label, "Not collected", column)

    discovery = snapshot.get("Discovery")
    discovery = discovery if isinstance(discovery, dict) else {}

    if filename == "01-Tenant-Inventory.md":
        tenant, reason = _section(discovery, "Tenant")
        tenant_id = discovery.get("TenantId") or snapshot.get("TenantId")
        if tenant_id:
            set_field("Tenant ID", tenant_id)
        if reason:
            set_unavailable(("Organization", "Tenant Name", "Primary Domain", "Additional Domains"))
        else:
            display_name = tenant.get("DisplayName")
            set_field("Organization", display_name)
            set_field("Tenant Name", display_name)
            context = report.get("TenantContext")
            context = context if isinstance(context, dict) else {}
            primary_domain = tenant.get("PrimaryDomain") or context.get("PrimaryDomain")
            set_field("Primary Domain", primary_domain)
            domains = tenant.get("VerifiedDomains")
            if isinstance(domains, list):
                additional = [
                    str(domain)
                    for domain in domains
                    if str(domain).casefold() != str(primary_domain or "").casefold()
                ]
                set_field("Additional Domains", ", ".join(additional) or "None")
        captured = discovery.get("GeneratedAtUtc") or snapshot.get("GeneratedAtUtc")
        if isinstance(captured, str) and captured:
            set_field("Assessment Date", captured.split("T", 1)[0])
        guest_count = snapshot.get("EnabledGuestCount")
        if isinstance(guest_count, int) and not isinstance(guest_count, bool):
            set_field("Guest Users", _count(snapshot, "EnabledGuestCount"))
        licensed_count = snapshot.get("LicensedUserCount")
        unlicensed_count = snapshot.get("UnlicensedUserCount")
        if (
            isinstance(licensed_count, int)
            and not isinstance(licensed_count, bool)
            and isinstance(unlicensed_count, int)
            and not isinstance(unlicensed_count, bool)
        ):
            set_field("Licensed Users", licensed_count)
            set_field("Unlicensed Users", unlicensed_count)
        elif isinstance(snapshot.get("EnabledMemberCount"), int):
            set_unavailable(("Licensed Users", "Unlicensed Users"))

        devices, device_reason = _section(snapshot, "ManagedDevices")
        device_rows = (
            "Total Managed Devices",
            "Windows Devices",
            "iOS Devices",
            "Android Devices",
            "macOS Devices",
        )
        if device_reason:
            set_unavailable(device_rows)
        else:
            set_field("Total Managed Devices", _count(devices, "DeviceRecordCount"))
            set_field("Windows Devices", _count(devices, "WindowsDeviceRecordCount"))
            operating_systems = devices.get("OperatingSystemCounts")
            if isinstance(operating_systems, list):
                os_counts = {"iOS Devices": 0, "Android Devices": 0, "macOS Devices": 0}
                for item in operating_systems:
                    if not isinstance(item, dict):
                        continue
                    operating_system = str(item.get("OperatingSystem", "")).casefold()
                    row = None
                    if "ios" in operating_system or "ipad" in operating_system or "iphone" in operating_system:
                        row = "iOS Devices"
                    elif "android" in operating_system:
                        row = "Android Devices"
                    elif "mac" in operating_system or "osx" in operating_system:
                        row = "macOS Devices"
                    count = item.get("Count")
                    if row and isinstance(count, int) and not isinstance(count, bool):
                        os_counts[row] += count
                for row, count in os_counts.items():
                    set_field(row, count)

        exchange, exchange_reason = _section(discovery, "Exchange")
        if exchange_reason:
            set_unavailable(("Shared Mailboxes", "Resource Mailboxes"))
        else:
            set_field("Shared Mailboxes", _count(exchange, "SharedMailboxCount"))
            set_field("Resource Mailboxes", _count(exchange, "ResourceMailboxCount"))

    elif filename == "02-Licensing-Assessment.md":
        licenses, reason = _section(discovery, "Licensing")
        license_rows = (
            "Business Premium",
            "E3",
            "E5",
            "F3",
            "Teams Rooms Pro",
            "Teams Rooms Basic",
        )
        if reason:
            set_unavailable(license_rows, (1, 2))
        else:
            sku_rows = {
                "O365_BUSINESS_PREMIUM": "Business Premium",
                "SPB": "Business Premium",
                "SPE_E3": "E3",
                "ENTERPRISEPACK": "E3",
                "SPE_E5": "E5",
                "ENTERPRISEPREMIUM": "E5",
                "M365_F3": "F3",
                "TEAMS_ROOMS_PRO": "Teams Rooms Pro",
                "MEETING_ROOM": "Teams Rooms Basic",
                "TEAMS_ROOMS_BASIC": "Teams Rooms Basic",
            }
            totals = {label: [0, 0] for label in license_rows}
            for item in licenses.get("Items", []):
                if not isinstance(item, dict):
                    continue
                label = sku_rows.get(str(item.get("SkuPartNumber", "")).upper())
                if label:
                    for index, key in enumerate(("Assigned", "Available")):
                        value = item.get(key)
                        if isinstance(value, int) and not isinstance(value, bool):
                            totals[label][index] += value
            for label, (assigned, available) in totals.items():
                set_field(label, assigned, 1)
                set_field(label, available, 2)

    elif filename == "03-Identity-Assessment.md":
        roles, reason = _section(discovery, "DirectoryRoles")
        role_rows = (
            "Global Administrator",
            "User Administrator",
            "Intune Administrator",
            "Exchange Administrator",
            "Teams Administrator",
        )
        if reason:
            set_unavailable(role_rows)
        else:
            counts = {label: 0 for label in role_rows}
            for item in roles.get("Items", []):
                if not isinstance(item, dict):
                    continue
                name = str(item.get("Name", "")).casefold()
                if name == "company administrator":
                    name = "global administrator"
                for label in role_rows:
                    if name == label.casefold():
                        counts[label] += sum(
                            int(item.get(key, 0))
                            for key in ("UserAssignments", "GroupAssignments")
                            if isinstance(item.get(key), int)
                            and not isinstance(item.get(key), bool)
                        )
                        break
            for label, count in counts.items():
                set_field(label, count)

        registration_status = snapshot.get("RegistrationDetailsStatus")
        enabled = snapshot.get("EnabledMemberCount")
        registered = snapshot.get("MfaRegisteredCount")
        unavailable = snapshot.get("RegistrationDetailsUnavailableCount", 0)
        if (
            registration_status == "Available"
            and isinstance(enabled, int)
            and not isinstance(enabled, bool)
            and isinstance(registered, int)
            and not isinstance(registered, bool)
            and isinstance(unavailable, int)
            and unavailable == 0
        ):
            value = (
                f"{registered / enabled:.0%} ({registered}/{enabled})"
                if enabled
                else "Not applicable (no enabled members)"
            )
            set_field("MFA Registration %", value)
        else:
            set_field("MFA Registration %", "Not collected")

    elif filename == "04-Intune-Assessment.md":
        devices, device_reason = _section(snapshot, "ManagedDevices")
        if device_reason:
            set_unavailable(
                ("Managed Devices", "Compliant Devices", "Non-Compliant Devices")
            )
        else:
            set_field("Managed Devices", _count(devices, "DeviceRecordCount"))
            set_field("Compliant Devices", _count(devices, "CompliantDeviceCount"))
            set_field("Non-Compliant Devices", _count(devices, "NoncompliantDeviceCount"))
        policies, policy_reason = _section(discovery, "Intune")
        if policy_reason:
            set_unavailable(("Compliance Policies", "Configuration Profiles"))
        else:
            set_field(
                "Compliance Policies",
                f"{_count(policies, 'CompliancePolicyCount')} policies",
            )
            set_field(
                "Configuration Profiles",
                f"{_count(policies, 'DeviceConfigurationProfileCount')} profiles",
            )

    elif filename == "05-Security-Assessment.md":
        score, reason = _section(snapshot, "SecureScore")
        if reason:
            set_field("Secure Score", "Not collected")
        else:
            current = score.get("CurrentScore")
            maximum = score.get("MaximumScore")
            if isinstance(current, (int, float)) and not isinstance(current, bool) and isinstance(maximum, (int, float)) and not isinstance(maximum, bool):
                set_field("Secure Score", f"{current:g} of {maximum:g}")
            else:
                set_field("Secure Score", "Not collected")

    elif filename == "06-Exchange-Assessment.md":
        exchange, reason = _section(discovery, "Exchange")
        rows = ("User Mailboxes", "Shared Mailboxes", "Resource Mailboxes")
        if reason:
            set_unavailable(rows)
        else:
            for label, key in (
                ("User Mailboxes", "UserMailboxCount"),
                ("Shared Mailboxes", "SharedMailboxCount"),
                ("Resource Mailboxes", "ResourceMailboxCount"),
            ):
                set_field(label, _count(exchange, key))

    elif filename == "08-Teams-Assessment.md":
        teams, reason = _section(discovery, "Teams")
        rows = ("Teams", "Private Teams", "Public Teams")
        if reason:
            set_unavailable(rows)
        else:
            for label, key in (
                ("Teams", "TeamCount"),
                ("Private Teams", "PrivateTeamCount"),
                ("Public Teams", "PublicTeamCount"),
            ):
                set_field(label, _count(teams, key))

    elif filename == "09-Azure-Assessment.md":
        azure, reason = _section(discovery, "Azure")
        resource_rows = {
            "VMs": "microsoft.compute/virtualmachines",
            "Storage Accounts": "microsoft.storage/storageaccounts",
            "App Services": "microsoft.web/sites",
            "Key Vaults": "microsoft.keyvault/vaults",
        }
        if reason:
            set_unavailable(tuple(resource_rows))
        else:
            resource_types = {
                str(item.get("ResourceType", "")).casefold(): item.get("Count")
                for item in azure.get("ResourceTypeCounts", [])
                if isinstance(item, dict)
            }
            for label, resource_type in resource_rows.items():
                count = resource_types.get(resource_type, 0)
                set_field(label, count if isinstance(count, int) else "Not collected")

    return updates


def _fill_template_fields(
    content: str,
    updates: dict[tuple[str, int], str],
) -> str:
    if not updates:
        return content
    before, marker, after = content.partition(DISCOVERY_START)
    lines = before.split("\n")
    applied: set[tuple[str, int]] = set()
    field_pattern = re.compile(
        re.escape(FIELD_START) + r".*?" + re.escape(FIELD_END)
    )
    for line_index, line in enumerate(lines):
        if not line.lstrip().startswith("|") or not line.rstrip().endswith("|"):
            continue
        cells = line.split("|")
        if len(cells) < 4:
            continue
        label = cells[1].strip()
        for (field_label, column), value in updates.items():
            if label != field_label:
                continue
            cell_index = column + 1
            if cell_index >= len(cells) - 1:
                raise ValueError(f"Discovery table field has no column: {label}")
            applied.add((field_label, column))
            cell = cells[cell_index]
            has_start = FIELD_START in cell
            has_end = FIELD_END in cell
            if has_start != has_end:
                raise ValueError(f"Discovery field markers are incomplete: {label}")
            if has_start:
                if cell.count(FIELD_START) != 1 or cell.count(FIELD_END) != 1:
                    raise ValueError(f"Discovery field markers are duplicated: {label}")
                cells[cell_index] = field_pattern.sub(
                    f"{FIELD_START} {value} {FIELD_END}",
                    cell,
                    count=1,
                )
            elif not cell.strip():
                cells[cell_index] = f" {FIELD_START} {value} {FIELD_END} "
            else:
                continue
            lines[line_index] = "|".join(cells)
    missing = updates.keys() - applied
    if missing:
        fields = ", ".join(sorted(label for label, _ in missing))
        raise ValueError(f"Discovery template fields were not found: {fields}")
    updated = "\n".join(lines)
    return updated + marker + after


def update_discovery_documents(
    tenant_root: Path,
    report: dict,
    snapshot: dict | None,
    template_root: Path,
    evidence_link: str | None = None,
) -> list[Path]:
    template_directory = template_root / DISCOVERY_TEMPLATE_DIR
    templates = sorted(template_directory.glob("*.md"))
    if not templates:
        raise FileNotFoundError(f"No discovery templates found in {template_directory}")

    target_directory = tenant_root / "Discovery"
    target_directory.mkdir(parents=True, exist_ok=True)
    updated = []
    for template in templates:
        target = target_directory / template.name
        content = target.read_text(encoding="utf-8") if target.exists() else template.read_text(encoding="utf-8")
        generated = _render_for_document(
            template.name,
            report,
            snapshot,
            evidence_link=evidence_link,
        )
        fields = _template_field_updates(
            template.name,
            report,
            snapshot if isinstance(snapshot, dict) else {},
        )
        updated_content = _replace_managed_block(
            _fill_template_fields(content, fields),
            generated,
        )
        temporary = target.with_suffix(".md.tmp")
        temporary.write_text(updated_content, encoding="utf-8")
        temporary.replace(target)
        updated.append(target)
    return updated
