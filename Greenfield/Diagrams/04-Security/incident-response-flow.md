# Security Incident Response

```mermaid
flowchart TD

    Alert[Security Alert]

    Alert --> Triage[Triage]

    Triage --> Severity{Severity?}

    Severity --> Critical[SEV1]

    Severity --> High[SEV2]

    Severity --> Medium[SEV3]

    Severity --> Low[SEV4]

    Critical --> Containment[Containment]

    High --> Containment

    Medium --> Investigation

    Low --> Investigation

    Containment --> Investigation

    Investigation --> Remediation

    Remediation --> Validation

    Validation --> Closure

    Closure --> Lessons[Lessons Learned]

```