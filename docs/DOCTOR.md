# ArchCrafted Doctor

Open a terminal on the PC you want to check. Run as your ordinary user.

```bash
archcrafted-doctor --issues
```

This shows warnings, failed checks and totals. Run `archcrafted-doctor` for the full
report, including skipped checks. Each issue includes a suggested next step.
The doctor runs on demand. It never asks for sudo, installs packages, refreshes
databases, contacts GitHub, restarts services or changes desktop settings.

## Getting the command

Fresh installations include it. On an existing installation the updater
offers to add missing launchers. To install the command immediately from the
reviewed checkout, run `bash install.sh --install-updater`. This installs
missing launcher links and user unit files without enabling timers. Keep the
checkout in place. To test directly, use `bash scripts/archcrafted-doctor.sh`.
A missing launcher warning is expected before setup.

## Focus on one area

| Command | What it checks |
|---|---|
| `archcrafted-doctor --system` | Completed installation, profile, space, running kernel module directory, optional snapshot hooks |
| `archcrafted-doctor --packages` | Required official packages for this profile, upgrade markers, Pacman lock, visible Pacman configuration leftovers and updater launchers |
| `archcrafted-doctor --desktop` | Current managed desktop files, live Hyprland errors and Noctalia configuration validation |
| `archcrafted-doctor --services` | Failed system and user units, NetworkManager and greetd activity |
| `archcrafted-doctor --security` | Installer repository and signature policy, nftables loader, managed fingerprint PAM rules and helper |
| `archcrafted-doctor --hardware` | PCI graphics vendor and device IDs, bound kernel drivers, connected display connectors, active display modes and scaling, lid and battery if exposed |

Combine groups as needed, for example `archcrafted-doctor --desktop --hardware`.
System, desktop and package checks share the installation record. Hardware-only
checks work independently of this record. Use a Hyprland terminal for live
display diagnostics. Connected connectors can include a disabled internal panel.

The terminal groups identical root and home readings only when it can confirm
shared storage. It uses local PCI names when available and always keeps the
device ID and driver. Battery health compares reported full capacity with design
capacity. Charge indicates how full the battery is now. Totals count diagnostic
checks, so a single check may span several lines and two storage checks may
share one line. JSON keeps the original per-check layout.

## Reading the results

- **FAIL** means a check detected a problem, such as a failed service.
- **WARN** means something needs review or could not be verified. The disk
  warning threshold is 5 GiB free on either the root or home filesystem.
- **INFO** includes observations such as custom files, which the updater preserves.
- **SKIP** means the check did not run or its data was unavailable.
- **OK** means that specific check passed.

For an incomplete install, `archcrafted-doctor --system` reports the last
recorded stage and log location when available. Older records can lack this
detail. An optional-package report is historical and appears as INFO even
if you have since installed the packages. Use [installation recovery](INSTALLATION.md#check-installation-status)
for a stopped installer or [troubleshooting](TROUBLESHOOTING.md) for other symptoms.

If an update marker is present, wait for a running update to finish. After an
interruption, inspect the Pacman log and follow [recovery guidance](SMART-UPDATER.md).
For pending desktop changes, review `archcrafted-update --plan`. The doctor
compares the current files with the checkout and reports local differences even
if the last migration record is stale. Use the [migration guide](MIGRATIONS.md)
for other settings, timers and application defaults.

A healthy firewall loader does not verify current kernel rules. Fingerprint
checks do not authenticate you or inspect enrollment. Snapshot hook presence
does not validate a restore. Unreadable directories under /etc can hide pending
files. Use [acceptance tests](ACCEPTANCE.md) for deeper checks. For available
package updates use `archcrafted-checkupdates`.

## Automation

`archcrafted-doctor --json` emits one JSON object with schema version 1, checkout
version, profile (null when unknown or unneeded), checks and summary counts.
Each check has a group, id, status, message and hint. The plain terminal report
uses color only on a compatible interactive terminal. Set NO_COLOR to disable it.

Exit status 0 means no warnings or failures. Status 1 means at least one warning
or failure. Status 2 indicates invalid usage or a root invocation. Inspect
skipped checks before relying on a report. Review unit and package names,
hardware information and file names before sharing the output.
