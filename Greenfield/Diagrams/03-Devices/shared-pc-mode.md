# Shared Warehouse Device Architecture

```mermaid
flowchart TD

    User[Warehouse User]

    User --> SignIn[User Sign-In]

    SignIn --> SharedPC[Shared PC Mode]

    SharedPC --> Apps[Warehouse Applications]

    Apps --> ERP[ERP]
    Apps --> WMS[Warehouse Management System]
    Apps --> Printing[Label Printing]
    Apps --> Scanner[Scanner Software]

    SharedPC --> Security[Security Controls]

    Security --> BitLocker[BitLocker]
    Security --> Defender[Defender]
    Security --> Firewall[Firewall]

    SharedPC --> Cleanup[Profile Cleanup]

    Cleanup --> StorageSense[Storage Sense]
    Cleanup --> ProfileRemoval[Inactive Profile Removal]

```