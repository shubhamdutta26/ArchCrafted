# ArchCrafted rebrand and compatibility

ArchCrafted is the public project name. Rename the existing GitHub repository
rather than creating a new one, so that history, issues, tags and releases are
preserved. Confirm the intended owner, remote and repository name first.

## Existing checkout

1. In GitHub, open the existing repository's **Settings > General** and set the
   repository name to `ArchCrafted`. Do not recreate the old repository name.
2. From your local checkout, inspect and update the remote, replacing OWNER
   with the actual owner (retain SSH if that is your authentication method):

   ```bash
   git remote -v
   git remote set-url origin https://github.com/OWNER/ArchCrafted.git
   git remote -v
   git fetch origin
   ```

   SSH alternative: `git remote set-url origin git@github.com:OWNER/ArchCrafted.git`.
   If an explicit push URL is configured, update it as well with
   `git remote set-url --push origin NEW_URL`.
3. Optionally rename the local checkout directory from its parent, only if the
   destination does not exist. No installed desktop files need to move.
4. Update any external links, bookmarks, scripts, CI callers, and release
   download references. See [GitHub's repository rename guidance](https://docs.github.com/en/repositories/creating-and-managing-repositories/renaming-a-repository).

## Stable installed-system identifiers

The branding change is intentionally not a configuration or data migration.
These examples retain the previous spelling for both fresh and existing installs:

| Identifier | Reason |
| --- | --- |
| `${XDG_STATE_HOME:-$HOME/.local/state}/arch-desktop/` | Logs, install lock, update inventory and backups. Some helpers use the default state path explicitly. |
| `/var/backups/arch-desktop-*` | Existing privileged backup naming. |
| `~/.config/hypr/arch-desktop/` and `~/.config/noctalia/arch-desktop.toml` | Existing module imports and guarded configuration paths. |
| `~/.config/git/arch-desktop.conf`, shell markers and font configuration | Existing includes and managed-file ownership checks. |
| `/etc/brave/policies/managed/arch-desktop.json` | Browser policy compatibility. |
| `/etc/sysctl.d/90-arch-desktop.conf`, NetworkManager drop-in and `inet arch_desktop` | Avoid duplicate security settings or firewall tables. |
| `/usr/local/share/arch-desktop/greeter/`, `arch-desktop-greeter-apply-theme`, `ARCH_DESKTOP_*` | Greeter assets, custom patch checksums, session handoff and local overrides. |

Do not bulk rename these paths, remove old state, or rerun the combined
installer to apply the rebrand. `--update` retains the existing installed-system
contract. Any future namespace migration requires a separate tested change.

## Release assets

New signing builds `archcrafted-TAG.tar.gz` and `archcrafted-TAG.tar.gz.sig`,
with the internal archive root `archcrafted/`. A current trusted bootstrap
expects that layout by default. For old assets use the optional
`--legacy-layout` argument; there is no silent fallback after a failed download
or verification. Old bootstrap copies expect the old layout and must be
updated before consuming new releases. Previously signed assets and tags are
not renamed or overwritten. The independent keyring requirement, version
check, download bounds and stable signing guard are unchanged.

No release tag or version bump is required for the rebrand itself. Complete
[release readiness](RELEASE.md) before publishing a stable release.
