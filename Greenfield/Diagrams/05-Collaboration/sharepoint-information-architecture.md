# SharePoint Information Architecture

```mermaid
flowchart TB

    Root[SharePoint Online]

    Root --> Operations[Operations Site]

    Root --> Warehouse[Warehouse Site]

    Root --> HR[HR Site]

    Root --> Finance[Finance Site]

    Root --> Leadership[Leadership Site]

    Operations --> OpsDocs[Operations Documents]

    Warehouse --> Inv[Inventory]

    Warehouse --> Ship[Shipping]

    Warehouse --> Rec[Receiving]

```