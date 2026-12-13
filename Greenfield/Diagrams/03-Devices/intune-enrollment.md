# Intune Enrollment Flow

```mermaid
flowchart TD

    Device[New Device]

    Device --> EntraJoin[Microsoft Entra Join]

    EntraJoin --> MDM[Automatic MDM Enrollment]

    MDM --> Config[Configuration Profiles]

    Config --> Compliance[Compliance Policies]

    Compliance --> Apps[Application Deployment]

    Apps --> Ready[Production Ready]

```