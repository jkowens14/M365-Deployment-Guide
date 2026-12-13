# Defender for Business Architecture

```mermaid
flowchart LR

    Devices[Managed Devices]

    Devices --> Defender[Defender for Business]

    Defender --> Antivirus[Antivirus]
    Defender --> EDR[Endpoint Detection & Response]
    Defender --> VM[Vulnerability Management]
    Defender --> ASR[Attack Surface Reduction]

    Antivirus --> Portal

    EDR --> Portal

    VM --> Portal

    ASR --> Portal

    Portal[Microsoft Defender Portal]

```