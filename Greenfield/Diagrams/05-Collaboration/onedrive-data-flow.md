# OneDrive Data Flow

```mermaid
flowchart LR

    User[User]

    User --> OneDrive[OneDrive Sync Client]

    OneDrive --> Cloud[OneDrive for Business]

    Cloud --> Share[File Sharing]

    Cloud --> Recovery[Version History]

```