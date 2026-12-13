# Identity Flow

```mermaid
flowchart TD

    User[User Sign-In]

    User --> Entra[Microsoft Entra ID]

    Entra --> CA[Conditional Access Evaluation]

    CA --> MFA{MFA Required?}

    MFA -->|Yes| Authenticator[Microsoft Authenticator]
    MFA -->|No| DeviceCheck

    Authenticator --> DeviceCheck[Device Compliance Check]

    DeviceCheck --> Compliant{Device Compliant?}

    Compliant -->|Yes| Access[Access Granted]

    Compliant -->|No| Block[Access Denied]

    Access --> Exchange[Exchange]
    Access --> Teams[Teams]
    Access --> SharePoint[SharePoint]
    Access --> OneDrive[OneDrive]

```