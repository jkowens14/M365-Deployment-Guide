# Logical Architecture

```mermaid
flowchart TB

    Users[Users]

    Users --> Identity[Microsoft Entra ID]

    Identity --> Authentication[Authentication Services]
    Identity --> ConditionalAccess[Conditional Access]
    Identity --> SSPR[Self-Service Password Reset]

    Authentication --> Productivity[Microsoft 365 Services]

    Productivity --> Exchange[Exchange Online]
    Productivity --> SharePoint[SharePoint Online]
    Productivity --> OneDrive[OneDrive]
    Productivity --> Teams[Microsoft Teams]

    Identity --> DeviceManagement[Intune]

    DeviceManagement --> Compliance[Compliance Policies]
    DeviceManagement --> Configuration[Configuration Profiles]
    DeviceManagement --> Autopilot[Windows Autopilot]

    Compliance --> Security[Microsoft Defender for Business]

    Security --> Devices[Managed Devices]

    Teams --> Rooms[Teams Rooms Basic]

```