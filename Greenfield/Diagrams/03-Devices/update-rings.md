# Windows Update Ring Strategy

```mermaid
flowchart LR

    Microsoft[Microsoft Updates]

    Microsoft --> Pilot[Pilot Ring]

    Pilot --> Early[Early Adopter Ring]

    Early --> Production[Production Ring]

    Production --> BroadDeployment[Organization Wide Deployment]

```