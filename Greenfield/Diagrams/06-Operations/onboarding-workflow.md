# User Onboarding Workflow

```mermaid
flowchart TD

    Request[New Hire Request]

    Request --> Account[Create Account]

    Account --> License[Assign License]

    License --> Groups[Assign Groups]

    Groups --> Device[Assign Device]

    Device --> MFA[Register MFA]

    MFA --> Complete[Ready for Work]

```