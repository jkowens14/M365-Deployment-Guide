# Conditional Access Decision Tree

```mermaid
flowchart TD

    Login[User sign-in]
    Login --> Auth{Authentication<br/>succeeds?}
    Auth -->|No| Deny1[Access denied]
    Auth -->|Yes| Scope[Evaluate applicable<br/>enabled policies]
    Scope --> Block{Any applicable<br/>block?}
    Block -->|Yes| Deny2[Access denied]
    Block -->|No| Controls{All applicable grant<br/>controls satisfied?}
    Controls -->|No| Deny3[Access denied]
    Controls -->|Yes| Allow[Access granted<br/>subject to service controls]

```

Only policies whose assignments and conditions match are enforced. For example, MFA and device compliance are both required when separate applicable policies require them. Report-only policies evaluate but do not enforce. Emergency and other approved exceptions must be reviewed per policy.