# High Level Architecture

```mermaid
flowchart TB

    User[Users]

    User --> Entra[Microsoft Entra ID]

    Entra --> CA[Conditional Access]
    Entra --> MFA[MFA]
    Entra --> SSPR[Self-Service Password Reset]

    CA --> Intune[Microsoft Intune]

    Intune --> Office[Office Devices]
    Intune --> Shared[Shared Warehouse Devices]

    Office --> Defender[Microsoft Defender for Business]
    Shared --> Defender

    Defender --> Exchange[Exchange Online]
    Defender --> SharePoint[SharePoint Online]
    Defender --> OneDrive[OneDrive]
    Defender --> Teams[Microsoft Teams]

    Teams --> TeamsRooms[Teams Rooms Basic]

```