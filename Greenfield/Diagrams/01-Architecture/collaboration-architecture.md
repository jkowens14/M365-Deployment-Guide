# Collaboration Architecture

```mermaid
flowchart TB

    Users[Users]

    Users --> Teams

    Users --> Exchange

    Users --> SharePoint

    Users --> OneDrive

    SharePoint --> Teams

    OneDrive --> Teams

    Exchange --> Teams

```