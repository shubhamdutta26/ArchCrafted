# Noctalia plugin maintenance

ArchCrafted keeps the shell and system package updates separate from optional
plugin code. Plugins run in the user's desktop session; a Git commit pin and
content hash establish reproducibility, not proof that the code is safe.
Review changes and test on a spare machine before promoting a lock.

## Fresh installs and existing desktops

- **Core:** Arch Updater, World Clock and Keybind Cheatsheet (Super+K).
- **Personal opt-in:** Tailscale. Its reviewed code is available in the
  personal profile but disabled until explicitly enabled in Noctalia Settings.
  If used, consider changing the refresh interval from 10 to 60 seconds to
  reduce repeated process launches; only authorize a local operator if the
  ability to change VPN settings from the widget is wanted.
- **Held:** Home Assistant 2.1.0 is not in the reviewed release lock.
  The integration can return after a source review of a credential-safe
  revision. Existing plugin settings and credentials are not altered.
- Built-in weather, clock and the rest of the native bar remain available.
- Fresh installs use only the exact reviewed plugin revisions in
  `sources/noctalia-plugin-lock.json`, staged before first login as a local
  Noctalia path source. Official and community moving Git sources are disabled;
  automatic plugin updates are off. No extra daemon or package is required.
- If the reviewed lock is absent, incompatible with the installed Noctalia
  package version, corrupt, or cannot be obtained, the installer uses the
  built-in bar without enabling plugins. Run `archcrafted-update` from a terminal.
  Super+K's plugin panel and the extra World Clock widget are not available in
  this fallback. An existing Noctalia configuration, settings override or local
  plugin source is not replaced by this fresh-install provisioning helper.
- Existing installations and normal ArchCrafted updates do not change the
  user's plugin settings, source selection or integrations. Existing Git
  sources remain manually maintained until explicitly migrated.

## Initial source review (Noctalia 5.8.0-1)

All five captured runtime trees matched the content hashes in the supplied
candidate lock (83 files in total). The review inspected the pinned manifests,
background service and sensitive command/network/file-operation paths. The
following disposition applies to the captured revisions, not future updates.

| Plugin | Version | Policy and findings |
|---|---|---|
| Arch Updater | 2.1.1 | Keep for notifications and the interactive ArchCrafted updater. Checks official versions then invokes the custom managed-AUR checker; the custom update command wins in terminal mode. Arch news is fetched from the official HTTPS feed. Disable the extra download-size query and default recursive config scan/automatic removal; hide the optional Polkit hint. Upstream still exposes manual rollback, background run, and Polkit/config actions; never use them for ArchCrafted maintenance. Do not install its bundled Polkit rule. Use native pacdiff and documented recovery. A widget count can be incomplete on AUR timeout, so use the CLI for a reliable failure/status check. |
| Keybind Cheatsheet | 0.3.5 | Keep. Local config parsing and `hyprctl binds -j` on startup/refresh; no network calls found in the reviewed scripts. It saves binding metadata, including actions, in its plugin data; never embed secrets in keybindings or publish the cache. Keep the generated category-file workaround. |
| World Clock | 1.3.0 | Keep. Local timezone formatting, persisted zones and a one-second in-shell update; no external package or network request in the reviewed service. |
| Tailscale | 1.1.3 | Opt-in only. Three CLI operations per refresh (status, preferences projected using jq, exit-node list); 10-second default can cost power. Actions include VPN, routing, SSH and exit-node changes, with whatever operator permissions the user granted. No new authorization rule is installed by ArchCrafted. |
| Home Assistant | 2.1.0 | Hold. Its `ha_token` is a plain string lacking `secret = true`. Native credential-redacted exports may include it. The token is sent as an Authorization header to the user-configured URL, including plain HTTP if configured; the service maintains a live event stream and reconnect loop. Require a reviewed secret-marked manifest (API 47+) with empty token default, and a trusted HTTPS endpoint before enabling on fresh systems. |

The four accepted identities and exact digests are recorded in
`sources/noctalia-plugin-lock.json`. All five manifests identify MIT; no
upstream plugin assets or code are vendored in ArchCrafted. Their external
dependency lists are descriptive, not an instruction to install every listed
tool (in particular, do not install Flatpak, Paru, or additional packages just
to satisfy optional updater features). No new package or daemon is added.

The lock is a scoped static review result, not a formal security audit or
proof of independent upstream provenance. The source was exported from the
working PC's local verified-origin cache; direct upstream retrieval was not
available in the audit environment. Native retrieval, path-source activation,
offline login and feature checks remain release gates.

**Existing Home Assistant users:** this change does not disable your active
widget. Avoid sharing raw Noctalia exports or settings, even exports made with
`--credentials omit`, until the plugin marks its token as secret. Use a trusted
HTTPS connection and a separate non-administrator account where practical;
rotate a token if it was exposed. ArchCrafted's desktop capture uses a leaf
allowlist excluding plugin settings. Keep plugin data and backups private.
See [Noctalia manifest settings](https://docs.noctalia.dev/noctalia/v5.8.0/plugins/development/manifest/).

## Capture the working versions

On the test PC with the desired plugins enabled and tested from their normal
Noctalia Git sources, run as your normal user:

```bash
cd ~/Projects/ArchCrafted
python3 scripts/noctalia_plugin_lock.py capture --include-integrations \
  > ~/Downloads/archcrafted-noctalia-plugin-lock.json &&
python3 scripts/noctalia_plugin_lock.py validate \
  ~/Downloads/archcrafted-noctalia-plugin-lock.json
```

Omit `--include-integrations` if neither personal integration is required.
This command reads cached Git source metadata and materialized plugin code
only, searches for commits whose exported files match the installed files,
and records the Noctalia package version, commit, plugin version/API and
SHA-256 content digest. It does not update plugins, read their settings/tokens,
or execute plugin code. Do not use a partial/empty capture if the command fails.
Never substitute the current branch HEAD without matching runtime files.
If the cache format changes, adapt the capture tool after checking the native
layout; do not copy credentials, settings, or the entire state directory.

## Intentional updates and review

1. When an upstream security fix, bug fix or Noctalia update warrants it,
   review the upstream diff from the currently approved commits. Check
   manifest/API, dependencies, file/command execution, network access,
   credential handling, license and any new permissions or polling.
2. On the **test PC**, use the native Git sources for candidate testing.
   In Settings → Plugins update relevant sources deliberately, or run
   `noctalia msg plugins update community` and/or
   `noctalia msg plugins update official`. These commands can hot-reload
   enabled plugins; do not run them on a production desktop merely to
   collect new versions. Check the effective versions and API compatibility.
3. Exercise the native acceptance checklist below, capture the candidate
   lock from the test PC, and compare the revisions/digests with the code
   reviewed in step 1. A capture by itself is not a review. Exclude held
   integrations from the approved lock; do not blindly copy candidate JSON.
   Home Assistant staging additionally refuses a manifest without the
   secret-marked empty token setting and API level 47 or higher.
4. Commit the approved candidate as `sources/noctalia-plugin-lock.json` in the
   project, with the review and native test results. Run the fixture suite and
   verify a fresh staged installation including offline first login before
   releasing the lock. No version is updated automatically by this workflow.
5. On existing machines that choose to migrate or update, stage the new
   reviewed source with the matching installed Noctalia package version:

   ```bash
   python3 scripts/noctalia_plugin_lock.py prepare --profile personal
   ```

   Use `--profile vanilla` for vanilla. The command verifies digests and
   manifest metadata, prints the local path, and does not activate anything.
   Preparation prefers a previously verified staged source, then the exact
   commit in Noctalia's expected-origin Git cache, and finally an HTTPS
   fetch if needed. It never uses the mutable checkout or materialized
   runtime files without checking against the lock. To forbid network
   access entirely:

   ```bash
   python3 scripts/noctalia_plugin_lock.py prepare --profile personal --offline
   ```

   If a pinned commit is missing from the local cache, the offline command
   stops without publishing an incomplete source. Alternatively, retain the
   source-only ZIP from the source review privately and explicitly import it:

   ```bash
   python3 scripts/noctalia_plugin_lock.py prepare --profile personal \
     --archive ~/Downloads/archcrafted-plugin-review.zip
   ```

   The ZIP uses `source/slug/relative-file` member names and contains only
   plugin source files, not Noctalia settings or credentials. It is read
   without extracting arbitrary ZIP paths, verifies every selected file
   against the reviewed lock, stages no held integrations, and never
   contacts the network. ZIP imports use ordinary non-executable files
   because the review ZIP does not authenticate executable permissions.
   A valid existing staged source is reused instead of reimporting.
   On a clean system without a cache or staged source, the installer still
   needs network access unless the matching reviewed source was staged
   beforehand. A failed fetch leaves the built-in bar available.

   Keep the old reviewed directory for rollback. Back up your Noctalia
   config and existing settings privately, then select the new local path
   source in Settings → Plugins (or edit the relevant source path in the
   config while logged out) and disable the moving official/community
   sources. Keep auto-update off. Inspect effective sources and enabled
   plugins; GUI overrides take precedence over declarative settings and
   local data-directory plugins can override the reviewed path. Do not
   remove unrelated plugins/settings blindly. Re-enable desired reviewed
   integrations individually if needed.

   ```bash
   noctalia msg plugins source list
   noctalia msg plugins list
   ```

   If a plugin fails, disable it or return to the previous known-good
   compatible path in Settings. The terminal updater remains available.
   Do not downgrade individual Arch system packages to satisfy an old
   plugin lock. If the Noctalia package has changed, test a new compatible
   lock instead. Existing staged paths are not silently rewritten or deleted.

## Native acceptance (before release)

- Confirm correct source and versions with the native source/plugin list;
  ensure no duplicate local overrides, remote sources or auto-updates.
- Native config validation passes; bar and session work after reboot,
  offline login, and restarting the shell.
- Arch Updater shows official/managed-AUR updates and invokes the interactive
  ArchCrafted updater, not automatic installation (see [smart updater](SMART-UPDATER.md)).
- Super+K opens the populated cheatsheet, searches and shows categories
  without the CPU-budget error (see [keybindings](KEYBINDINGS.md)).
- World Clock works; opt-in integrations work only when configured, with
  private credentials. Check idle CPU, wakeups, and network use.
- Missing lock, mismatch or unavailable fetch leaves a functional native
  bar, with no unreviewed plugin enabled.
- Repeat on a normal installed desktop with existing personal settings;
  verify the daily-driver update does not overwrite them.

See [Noctalia's plugin configuration and source model](https://docs.noctalia.dev/noctalia/v5.8.0/plugins/)
and [plugin catalog and precedence](https://docs.noctalia.dev/noctalia/v5.3.0/plugins/development/workflow/).
