# User Offboarding Workflow

```mermaid
flowchart TD

    Departure[Termination Request]

    Departure --> Disable[Block Sign-In]

    Disable --> License[Remove License]

    License --> Data[Transfer Data]

    Data --> Archive[Archive Mailbox]

    Archive --> Device[Recover Device]

    Device --> Complete[Process Complete]

```