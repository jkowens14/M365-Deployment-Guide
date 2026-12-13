# Operating Model

```mermaid
flowchart TB

    Business["Business Stakeholders"]

    ServiceDesk["Service Desk"]

    Admins["M365 Administrators"]

    Platform["Microsoft 365 Platform"]

    Security["Security Operations"]

    Business --> ServiceDesk

    ServiceDesk --> Admins

    Admins --> Platform

    Platform --> Security

    Security --> Admins

    Admins --> ServiceDesk

```