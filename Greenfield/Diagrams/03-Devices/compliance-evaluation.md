# Device Compliance Evaluation

```mermaid
flowchart TD

    Device[Managed Device]

    Device --> Encryption{BitLocker Enabled?}

    Encryption -->|No| NonCompliant[Non-Compliant]

    Encryption -->|Yes| SecureBoot{Secure Boot Enabled?}

    SecureBoot -->|No| NonCompliant

    SecureBoot -->|Yes| Defender{Defender Healthy?}

    Defender -->|No| NonCompliant

    Defender -->|Yes| Firewall{Firewall Enabled?}

    Firewall -->|No| NonCompliant

    Firewall -->|Yes| Compliant[Compliant Device]

    Compliant --> Access[Conditional Access Grant]

    NonCompliant --> Block[Conditional Access Block]

```