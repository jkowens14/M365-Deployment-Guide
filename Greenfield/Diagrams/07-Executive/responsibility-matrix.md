# Responsibility Matrix

```mermaid
flowchart LR

    Sponsor["Executive Sponsor"]

    PM["Project Manager"]

    Admin["M365 Administrator"]

    ServiceDesk["Service Desk"]

    Security["Security Team"]

    Users["End Users"]

    Sponsor --> Governance["Governance"]

    PM --> Delivery["Project Delivery"]

    Admin --> Platform["Platform Management"]

    Security --> Protection["Security Oversight"]

    ServiceDesk --> Support["User Support"]

    Users --> Adoption["Business Adoption"]

```