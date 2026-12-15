# Microsoft 365 Deployment Guide

This repository provides a practical documentation package for planning, assessing, deploying, and operating Microsoft 365 environments.

## Choose a workflow

### Starting a new deployment

Use [Greenfield/README.md](Greenfield/README.md) for a cloud-only Microsoft 365 Business Premium reference architecture. Continue with the solution design document and implementation volumes:

1. [Solution Design Document](Greenfield/Docs/01-Solution-Design-Guide/01-Solution-Design-Document.md)
2. [Foundation and Identity](Greenfield/Docs/02-Implementation-Guide/Volume-1-Foundation-and-Identity.md)
3. [Endpoint Management](Greenfield/Docs/02-Implementation-Guide/Volume-2-Endpoint-Management.md)
4. [Security](Greenfield/Docs/02-Implementation-Guide/Volume-3-Security.md)
5. [Collaboration](Greenfield/Docs/02-Implementation-Guide/Volume-4-Collaboration.md)
6. [Operations and Production Readiness](Greenfield/Docs/02-Implementation-Guide/Volume-5-Operations.md)

### Assessing an existing tenant

Use [Brownfield/Assessment-Framework/README.md](Brownfield/Assessment-Framework/README.md) and follow the assessment workflow:

1. [Discovery](Brownfield/Assessment-Framework/Discovery-Process.md)
2. [Assessment methodology](Brownfield/Assessment-Framework/Assessment-Methodology.md)
3. [Tenant audit checklist](Brownfield/Assessment-Framework/Tenant-Audit-Checklist.md)
4. [Gap analysis](Brownfield/Current-State-vs-Target-State.md)
5. [Risk register](Brownfield/Risk-Register/Risk-Register.md)
6. [Remediation roadmap](Brownfield/Remediation-Roadmap/Remediation-Tracker.md)

## Repository areas

- [Brownfield/](Brownfield/) - tenant discovery, assessment, risk, and remediation materials.
- [Greenfield/](Greenfield/) - target architecture, implementation guides, and Mermaid diagrams.
- [Shared/](Shared/) - reusable standards and Copilot prompt templates.
- [Tools/](Tools/) - scripts and external-tool guidance.

## Audience

This repository is intended for Microsoft 365 architects, engineers, consultants, tenant administrators, and operational teams.

## Safe customization

- Treat every guide as a baseline, not an undocumented approval to change a production tenant.
- Review configurations against the tenant's license entitlements and regulatory requirements.
- Validate all changes in a test tenant or a pilot ring before production deployment.
- Do not place credentials, secrets, customer data, or tenant identifiers in committed files.
- Use placeholders such as `company.example` and `tenant-id` for examples.

## Document status

Documents use a three-level status convention:

- **Draft** - incomplete and subject to change.
- **Review** - technically complete and awaiting stakeholder or Microsoft product validation.
- **Approved** - formally accepted for the documented scope.

Each engagement should retain its own reviewed copy and change history. Microsoft product behavior can change; record the validation date when applying a guide.

## Validation

Run the repository documentation checks before submitting changes:

```bash
python3 scripts/check-docs.py
```

After a Maester run, update the tenant-specific Brownfield assessment, risk, and remediation records with:

```bash
python3 scripts/maester-to-markdown.py
```

For the comprehensive sequence—connect to supported Microsoft 365 services, run Maester's long-running and preview tests plus enabled packs, archive the report, and import it—use the baseline runner:

```powershell
pwsh -File ./Tools/Maester/Run-Baseline.ps1
```

See [Run-Maester.md](Tools/Maester/Run-Maester.md) for prerequisites, tenant confirmation, and manual recovery steps.

To collect tenant discovery without running Maester, use:

```powershell
pwsh -File ./Tools/Maester/Collect-TenantDiscovery.ps1 -TenantId "<tenant-guid>"
```

This refreshes tenant-local discovery worksheets and stores aggregate CSV/JSON reports, policy/configuration JSON, and current-state/gap-analysis review drafts in the Git-ignored tenant workspace. It automatically refreshes only the managed **Discovery Evidence Review** section in the tenant assessment, both after standalone discovery and during Maester imports, with a backup in the run's evidence folder. Potential gaps remain prompts for human review; no gap decisions or assessor-authored content are overwritten. Identifier-level exports are opt-in. See the [Discovery Process](Brownfield/Assessment-Framework/Discovery-Process.md) for output details, permissions, and evidence-handling guidance.

To review and edit remediation items, or browse Brownfield and Greenfield guides, in a local browser dashboard:

```bash
python3 scripts/remediation-dashboard.py --tenant-key <primary-domain>
```

By default, the importer reads the newest JSON result in `test-results/` and maintains the tenant workspace under `Brownfield/Tenants/<primary-domain>/`. Tenant-specific assessments and raw results are ignored by Git by default; review and sanitize them before sharing.