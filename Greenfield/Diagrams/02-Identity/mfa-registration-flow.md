# MFA Registration Flow

```mermaid
flowchart TD

    User[User First Sign-In]

    User --> Registration[Registration Campaign]

    Registration --> Authenticator[Install Microsoft Authenticator]

    Authenticator --> QR[Scan QR Code]

    QR --> Verification[Test Authentication]

    Verification --> Success[MFA Registered]

    Success --> Access[Access Granted]

```