# Windows Autopilot Provisioning

```mermaid
flowchart TD

    Vendor[Vendor Shipment]

    Vendor --> Import[Import Autopilot Hash]

    Import --> Profile[Assign Autopilot Profile]

    Profile --> User[User Receives Device]

    User --> OOBE[Windows OOBE]

    OOBE --> EntraJoin[Microsoft Entra Join]

    EntraJoin --> IntuneEnroll[Intune Enrollment]

    IntuneEnroll --> Apps[Application Deployment]

    Apps --> Policies[Compliance Policies]

    Policies --> Validation[Device Validation]

    Validation --> Production[Production Ready]

```