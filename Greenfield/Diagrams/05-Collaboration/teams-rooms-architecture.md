# Teams Rooms Architecture

```mermaid
flowchart TD

    RoomDevice[Teams Room Device]

    RoomDevice --> Resource[Resource Account]

    Resource --> License[Teams Rooms Basic]

    Resource --> Mailbox[Room Mailbox]

    Mailbox --> Exchange[Exchange Online]

    RoomDevice --> TeamsAdmin[Teams Admin Center]

    RoomDevice --> VendorPortal[Vendor Management Portal]

    VendorPortal --> Logitech[Logitech Sync]

    VendorPortal --> Poly[Poly Lens]

    VendorPortal --> Neat[Neat Pulse]

    VendorPortal --> Yealink[Yealink Management]

```