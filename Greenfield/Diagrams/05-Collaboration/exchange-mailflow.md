# Exchange Online Mail Flow

```mermaid
flowchart LR

    Internet[Internet]

    Internet --> EOP[Exchange Online Protection]

    EOP --> Defender[Safe Links & Safe Attachments]

    Defender --> Mailbox[Exchange Online Mailbox]

    Mailbox --> Outlook[Outlook]

    Outlook --> Mailbox

```