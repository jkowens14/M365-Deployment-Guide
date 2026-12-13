# Conditional Access Decision Tree

```mermaid
flowchart TD

    Login[User Login]

    Login --> UserCheck{User Account Valid?}

    UserCheck -->|No| Deny1[Access Denied]

    UserCheck -->|Yes| MFA{MFA Satisfied?}

    MFA -->|No| Deny2[Access Denied]

    MFA -->|Yes| Device{Compliant Device?}

    Device -->|No| Deny3[Access Denied]

    Device -->|Yes| Allow[Access Granted]

```