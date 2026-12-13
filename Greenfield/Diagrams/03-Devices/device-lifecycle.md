# Device Lifecycle

```mermaid
flowchart TD

    Procurement[Procurement]

    Procurement --> Autopilot[Autopilot Registration]

    Autopilot --> Deployment[Deployment]

    Deployment --> UserAssignment[User Assignment]

    UserAssignment --> Operations[In Service]

    Operations --> Compliance[Compliance Monitoring]

    Compliance --> Repair{Issue?}

    Repair -->|No| Operations

    Repair -->|Yes| Support[Support / Remediation]

    Support --> Operations

    Operations --> Retirement[Retirement]

    Retirement --> Wipe[Device Wipe]

    Wipe --> Disposal[Disposal or Reuse]

```