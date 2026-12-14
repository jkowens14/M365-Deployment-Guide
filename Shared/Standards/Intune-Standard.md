# Intune Standard

## Purpose

Define baseline Microsoft Intune enrollment and device-management controls.

## Device ownership

- Prefer Microsoft Entra Join for corporate Windows devices.
- Require Intune enrollment and a supported Windows version.
- Use Windows Autopilot for supported corporate device provisioning.
- Use Shared PC or assigned-device configuration only for documented scenarios.
- Record the device owner and primary user.

## Enrollment

- Require enrollment restrictions to reject unsupported or unapproved device types.
- Use least-permissive scope tags and groups.
- Deploy baseline policies before sensitive applications.
- Use pilot assignments before broad rollout.

## Compliance

Minimum baseline controls include supported OS build, device encryption, Defender status, security configuration, and approved account state.

Noncompliant devices should receive Conditional Access restrictions for sensitive corporate resources.

## Operations

- Review stale devices and failed deployments monthly.
- Verify encryption and compliance reports with endpoint evidence.
- Retire devices through a defined wipe, removal, and asset-disposal process.
- Monitor enrollment failures and configuration-profile conflicts.