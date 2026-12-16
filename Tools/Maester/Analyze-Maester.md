# Analyze Maester Results

Maester output provides test evidence, but findings should be reviewed before they become risks or remediation actions.

## Review process

1. Confirm the tenant and run date.
2. Separate passed, failed, not applicable, and unable-to-run outcomes.
3. Confirm license entitlements and test prerequisites.
4. Validate failed controls in the relevant Microsoft 365 portal.
5. Identify dependencies and compensating controls.
6. Determine impact and likelihood.
7. Assign a P1-P4 priority.
8. Create findings in the assessment report.
9. Review generated findings; promote only validated, decision-ready risks into the assessed risk register.
10. Add owned actions to the remediation tracker.

## Do not assume

- A passing test proves every related control is operational.
- A failing test proves that a feature is absent.
- Licensing information proves policy enforcement.
- One test result proves the absence of compensating controls.
- A portal screen proves consistent tenant-wide coverage.

## Required evidence

Retain only the evidence needed for the engagement:

- Report filename and generated timestamp
- Test name and test result
- Relevant policy or resource ID
- Portal confirmation
- Owner and review date
- Remediation and reassessment status

Use [Assessment-Template.md](../../Brownfield/Assessment-Framework/Assessment-Template.md), [Risk-Register.md](../../Brownfield/Risk-Register/Risk-Register.md), and [Remediation-Tracker.md](../../Brownfield/Remediation-Roadmap/Remediation-Tracker.md).

## Update tenant Brownfield records

```bash
python3 scripts/maester-to-markdown.py test-results/TestResults-YYYY-MM-DD-HHMMSS.json
```

With no report argument, the script uses the newest `TestResults-*.json` in `test-results/`. It uses `TenantContext.PrimaryDomain` as the tenant folder key by default. Pass `--tenant-key` with the existing folder name to keep the same workspace if the tenant's primary domain changes, or to choose a stable alias when the report has no primary domain:

```bash
python3 scripts/maester-to-markdown.py
python3 scripts/maester-to-markdown.py --tenant-key contoso.example
```

The importer updates these existing Brownfield documents in a tenant-specific workspace:

- `Brownfield/Tenants/<primary-domain>/Assessments/Current-State-vs-Target-State.md`
- `Brownfield/Tenants/<primary-domain>/Assessments/Risk-Register.md`
- `Brownfield/Tenants/<primary-domain>/Assessments/Remediation-Tracker.md`

The Current State vs Target State document includes a summary near the Gap Matrix with Open, Closed, and Total counts by assessment area (Identity, Endpoint Management, Security, and Collaboration) and a separate P1-P4 priority breakdown. The importer first categorizes by finding title; it uses service metadata only when the title has no clear area match. Ambiguous or unmatched items appear under Unassigned / Other. Azure, Licensing, and Operations can be assigned manually in the dashboard, and manual categories are retained by later imports. Complete and Closed tracker statuses count as closed; all other statuses, including Validation Pending, count as open. Dashboard edits refresh the counts immediately. The area-by-area Priority prompts are removed, while the Gap Matrix retains its per-control Priority column. Suggested priorities are not Maester severity or an independent risk score.

The risk register imports failed and investigate results into **Findings for Risk Review**, not as automatically confirmed risks. Review applicability, evidence, scope, and confidence; write a cause-event-impact statement before assigning an assessed-risk status. The dashboard calculates inherent and residual scores, records treatment and acceptance decisions, supports linking duplicate findings to an assessed risk, and preserves edits on later imports. A passing Maester result does not close an accepted or open risk; review evidence and residual risk first.

Raw Maester reports and companion evidence are archived under the tenant's dated `Results/` folders. Subsequent runs compare test IDs and statuses with the previous archived report. Stable test IDs keep records aligned; passing results are marked for closure review, not automatically closed.

For each tracked remediation, the importer also creates `Brownfield/Tenants/<primary-domain>/Evidence/<remediation-id>/` and adds a folder link in the `Validation Evidence` column. Save redacted screenshots, sanitized exports, or other approved evidence in that folder, then replace the folder link with a direct file link. The importer preserves manually maintained owner, priority, risk, remediation status, target date, and validation fields in its managed tables.

Only failed and investigate results become findings. Errors are listed separately because they indicate the test could not be evaluated; skipped and not-run tests are included in run counts but are not treated as findings.

When test titles or service metadata directly match a listed control area, the importer adds a dated, plain-language summary and report link to that row's `Current State` cell and the area-specific Current State section. It explains counts as checks that passed, flagged a possible issue, need manual review, could not be checked, were skipped, or were not run; it does not put internal test IDs in the summary. Snapshot observations are likewise phrased as readable sentences while retaining measured counts and their limitations. The importer refreshes its own observations on later imports and preserves manually entered current-state text. These summaries are supporting evidence, not a confirmed gap or a full-coverage claim; target state, gap, and priority remain for reviewer validation.

The assessment template's reference target is based on the approved Greenfield Microsoft 365 Business Premium architecture and its implementation guides. On import, blank Identity, Endpoint Management, Security, and Collaboration target-state sections are filled from that reference. Existing tenant-specific target text is preserved. Confirm that the reference architecture fits the tenant's licensing, scope, and approved exceptions before using it as a binding requirement.

When `Run-Baseline.ps1` produces a `-tenant-snapshot.json` companion, it updates the four current-state sections with aggregate directory/domain/Conditional Access, Intune managed-device, Secure Score, and Teams-group inventory, alongside MFA registration and Conditional Access targeting in the MFA matrix row. The file contains counts only, not account, group, or device identifiers. Registration reporting requires an Entra ID P1 or P2 license; if the tenant does not have one, the importer marks registration data unavailable while still reporting policy-target coverage. Once the license is available, a later baseline run will collect registration counts without changing the workflow. The registration report does not include `accountEnabled`, so the collector matches it to the enabled-member directory list by object ID. `MFA registered` and `MFA-capable` are distinct measures. Policy targeting is only an assignment snapshot: application, location, device, risk, and other sign-in conditions can narrow when a policy applies. Authentication-strength policies are not treated as equivalent to an explicit built-in `mfa` grant. Intune records, Secure Score, domain, and Teams-group counts are inventory signals, not configuration or effectiveness assessments. If a service source is unavailable, the snapshot identifies it as unavailable; do not treat missing data as zero. A plain importer run without the companion retains Maester test observations.

`Brownfield/Tenants/` and `test-results/` are ignored by Git because tenant reports can contain tenant identifiers and user or device data. Review and sanitize any tenant-specific material before intentionally sharing it.

## Edit the tracker in a local dashboard

Start the dashboard from the repository root:

```bash
python3 scripts/remediation-dashboard.py --tenant-key contoso.com
```

Replace `contoso.com` with the tenant's primary domain. Open `http://127.0.0.1:8765` in a browser. In the Remediation section, select a tenant, then switch between its current-state assessment, remediation tracker, and risk register. Both trackers are editable; risk entries can be added, assessed, accepted, linked to duplicate findings, and reviewed by status or due date. Changes apply only to the selected tenant and are preserved by later Maester imports. The other top-level tabs provide searchable Brownfield and Greenfield documentation. Browse the horizontal, collapsible folder navigation (Overview is first) and select a guide to read its formatted contents. Mermaid flowcharts and Gantt timelines render locally without external services. The documentation reader is read-only and excludes tenant workspaces and evidence. In the remediation tracker, filter by priority, status, or category, group by priority or category, search by title, category, or owner, select a finding, and save changes in its detail panel. Categories can be corrected manually; the importer preserves those overrides. Use **Upload evidence** to add a file of up to 8 MB; it is saved in that remediation's `Evidence/` folder and linked in the `Validation Evidence` column. Existing files are not overwritten. Stop the local server with Ctrl+C. Use `--port` if port 8765 is already occupied.

The tenant tabs also include **Discovery assessment**. Select one of the tenant's nine discovery Markdown files, edit its Markdown, and save it from the dashboard. The importer creates those tenant-scoped copies and refreshes only the `Automated Discovery` block after later baseline runs; assessor notes outside that block are retained. The collected inventory includes sources already used by the baseline plus license, active-role, Intune policy, Teams visibility, SharePoint site, Exchange mailbox, and Azure resource counts where the appropriate read access or pre-existing service connection is available. Unavailable sources are explicitly labeled, and qualitative controls remain for assessor review. See [Discovery-Process.md](../../Brownfield/Assessment-Framework/Discovery-Process.md) for collection limits and permissions.