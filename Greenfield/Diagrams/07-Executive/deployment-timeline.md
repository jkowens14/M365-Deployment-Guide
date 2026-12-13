# Deployment Timeline

```mermaid
gantt

    title Microsoft 365 Greenfield Deployment

    dateFormat YYYY-MM-DD

    section Foundation

    Tenant Build            :done, p1, 2027-01-01, 5d
    Identity Configuration  :done, p2, after p1, 5d

    section Endpoint

    Intune Configuration    :p3, after p2, 7d
    Autopilot Deployment    :p4, after p3, 5d

    section Security

    Defender Deployment     :p5, after p4, 5d
    Security Validation     :p6, after p5, 5d

    section Collaboration

    Exchange Online         :p7, after p6, 4d
    SharePoint Online       :p8, after p7, 4d
    Teams Deployment        :p9, after p8, 3d

    section Pilot

    Pilot Execution         :p10, after p9, 14d

    section Rollout

    Production Rollout      :p11, after p10, 21d

```