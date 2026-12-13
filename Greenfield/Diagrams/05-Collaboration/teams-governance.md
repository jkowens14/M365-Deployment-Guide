# Teams Governance

```mermaid
flowchart TB

    Teams[Microsoft Teams]

    Teams --> Operations

    Teams --> Warehouse

    Teams --> HR

    Teams --> Finance

    Teams --> Leadership

    Teams --> GuestAccess[Guest Access]

    Teams --> ExternalAccess[External Access]

    GuestAccess --> Approval[Approval Process]

    ExternalAccess --> AllowedDomains[Approved Domains]

```