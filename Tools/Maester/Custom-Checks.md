# Custom Maester Checks

Custom checks should supplement, not replace, built-in Maester tests or Microsoft-recommended baselines.

## Use custom checks for

- Organization-specific configuration requirements
- Internal naming conventions
- Controlled external sharing exceptions
- Approved break-glass account rules
- Intune assignment policy requirements
- Documented Teams and SharePoint governance
- Checks that combine multiple tenant signals

## Check design

Every custom check should document:

- Check ID and name
- Business or security requirement
- Tenant scope
- Required license
- Required permissions
- Expected state
- Evidence output
- Failure severity
- Remediation guidance
- False-positive conditions
- Owner
- Test tenant and pilot validation date

## Guardrails

- Use read-only operations by default.
- Do not embed credentials or customer data.
- Do not accept wildcarded tenant or resource IDs.
- Make environment-specific values configurable.
- Handle not-applicable and unable-to-query states separately.
- Emit deterministic output that can be exported to the assessment package.
- Review for breaking changes whenever the relevant module or Microsoft service changes.

## Validation

Test each custom check against:

- A compliant resource
- A noncompliant resource
- A missing or deleted resource
- A permission-limited identity
- A not-yet-licensed service
- A test tenant representative of the production tenant

Record the result and have a second reviewer validate the test logic before it is used for executive reporting.