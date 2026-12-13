# Attack Surface Reduction Design

```mermaid
flowchart TD

    Threat[Threat]

    Threat --> Macro[Macro Attack]

    Threat --> Credential[Credential Theft]

    Threat --> Script[Malicious Script]

    Threat --> Email[Email Executable]

    Macro --> ASR

    Credential --> ASR

    Script --> ASR

    Email --> ASR

    ASR[Attack Surface Reduction]

    ASR --> Block[Blocked]

```