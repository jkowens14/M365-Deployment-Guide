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
9. Add active risks to the risk register.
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

Raw Maester reports and companion evidence are archived under the tenant's dated `Results/` folders. Subsequent runs compare test IDs and statuses with the previous archived report. Stable test IDs keep records aligned; passing results are marked for closure review, not automatically closed.

For each tracked remediation, the importer also creates `Brownfield/Tenants/<primary-domain>/Evidence/<remediation-id>/` and adds a folder link in the `Validation Evidence` column. Save redacted screenshots, sanitized exports, or other approved evidence in that folder, then replace the folder link with a direct file link. The importer preserves manually maintained owner, priority, risk, remediation status, target date, and validation fields in its managed tables.

Only failed and investigate results become findings. Errors are listed separately because they indicate the test could not be evaluated; skipped and not-run tests are included in run counts but are not treated as findings.

`Brownfield/Tenants/` and `test-results/` are ignored by Git because tenant reports can contain tenant identifiers and user or device data. Review and sanitize any tenant-specific material before intentionally sharing it.

## Edit the tracker in a local dashboard

Start the dashboard from the repository root:

```bash
python3 scripts/remediation-dashboard.py --tenant-key contoso.com
```

Replace `contoso.com` with the tenant's primary domain. Open `http://127.0.0.1:8765` in a browser. Filter by priority or status, search by title or owner, select a finding, and save changes in its detail panel. Use **Upload evidence** to add a file of up to 8 MB; it is saved in that remediation's `Evidence/` folder and linked in the `Validation Evidence` column. Existing files are not overwritten. Changes are written directly to the tenant's `Remediation-Tracker.md`, so a later Maester import preserves them. Stop the local server with Ctrl+C. Use `--port` if port 8765 is already occupied.