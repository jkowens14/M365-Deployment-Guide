# Security Operations Flow

```mermaid
flowchart LR

    Defender[Microsoft Defender]

    Defender --> Alerts[Security Alerts]

    Alerts --> Triage[Triage]

    Triage --> Investigation

    Investigation --> Remediation

    Remediation --> Closure

```