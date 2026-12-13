# Physical Architecture

```mermaid
flowchart TB

    subgraph Warehouse
        SharedPC1[Shared Warehouse PCs]
        Printers[Shipping Printers]
        Scanners[Barcode Scanners]
    end

    subgraph Office
        OfficePCs[Office Workstations]
        Laptops[Company Laptops]
    end

    subgraph MeetingRooms
        TeamsRooms[Teams Rooms Devices]
    end

    subgraph Microsoft365
        Entra[Microsoft Entra ID]
        Intune[Microsoft Intune]
        Defender[Defender for Business]
        Exchange[Exchange Online]
        SharePoint[SharePoint Online]
        Teams[Microsoft Teams]
    end

    SharedPC1 --> Entra
    SharedPC1 --> Intune
    SharedPC1 --> Defender

    OfficePCs --> Entra
    OfficePCs --> Intune
    OfficePCs --> Defender

    Laptops --> Entra
    Laptops --> Intune
    Laptops --> Defender

    TeamsRooms --> Teams
    TeamsRooms --> Exchange

    Entra --> Exchange
    Entra --> Teams
    Entra --> SharePoint

```