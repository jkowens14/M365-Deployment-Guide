# Break Glass Access Flow

```mermaid
flowchart TD

    Issue[Admin Cannot Access Tenant]

    Issue --> Evaluate[Determine Outage Scope]

    Evaluate --> BreakGlass[Use Break Glass Account]

    BreakGlass --> Access[Emergency Access]

    Access --> Remediation[Restore Services]

    Remediation --> DisableSession[Terminate Session]

    DisableSession --> Audit[Review Sign-In Logs]

```