# LazyVim lock maintenance

ArchCrafted pins the base starter in `sources/lazyvim-starter.commit` and requires
a maintainer-reviewed `sources/lazyvim-lock.json` for new full/application
installations. Both profiles use **the same base lock** before the personal Nord
fallback and appearance files are applied. Existing editors and
`archcrafted-update` are not changed by the repository lock.

The lock pins Git commits, not the whole machine. The installer pre-fetches
locked `lazy.nvim` and `LazyVim` commits from their upstream Git repositories
before running Neovim, uses `:Lazy! restore` rather than `:Lazy! sync`, and checks
the resulting lock contents, installed plugin directory set and actual HEAD
commits. A missing, malformed or drifting lock fails instead of silently
resolving a fresh plugin set and marking an installation complete. Neovim runs
as the ordinary user after the installer invalidates its sudo timestamp.

This is a reproducibility check, not a sandbox, signature verification or
proof that every plugin source is safe. Lazy may discover and install an
unexpected spec during startup before the post-restore check detects drift.
Review the starter and plugin graph as well as commits. Mason binaries,
Tree-sitter parsers, plugin build artifacts, Neovim/Pacman versions and optional
personal plugins are not fully pinned by this lock.

## Initial baseline (AC-03)

The repository contains the 32-entry base lock supplied from the test PC.
The validator has checked its structure; native restoration, independent review
of the underlying plugin revisions and starter provenance still need acceptance.
The following procedure documents how to capture or replace that baseline safely.

On the known-working test PC, get the installation record from a full
ArchCrafted install. The installer saved its base lock **before** applying
personal dotfiles. Do not use a customized live editor lock blindly.

```bash
cd ~/Projects/ArchCrafted
run=$(cat ~/.local/state/arch-desktop/install.lock/run)
cp "$run/lazy-lock.json" /tmp/archcrafted-base-lazy-lock.json

python3 scripts/lazyvim-lock.py validate /tmp/archcrafted-base-lazy-lock.json
```

Review the JSON and its plugin repositories/commits from the recorded installation.
Check that this record belongs to the same reviewed starter commit by comparing
`"$run/lazyvim-starter.commit"` with `sources/lazyvim-starter.commit`.
If the archived lock is unavailable or belongs to another starter, obtain a
candidate on a disposable Arch test environment using the intended starter,
not by guessing commits or copying the personal editor's current lock.
After review:

```bash
cp /tmp/archcrafted-base-lazy-lock.json sources/lazyvim-lock.json
python3 scripts/lazyvim-lock.py validate sources/lazyvim-lock.json
git add sources/lazyvim-lock.json
git diff --cached -- sources/lazyvim-lock.json
```

The candidate is not a release-ready lock until it has passed native
restore, first offline login and editor health checks. Keep the lockfile in
the same reviewed Git commit/release as the starter and installer.
On the development branch without a lock, `--plan` reports that a review lock
is required; fresh full/application installs stop before package changes.
An existing desktop update does not require or overwrite the baseline lock.

## Native restore smoke test without touching your normal editor

Use a backed-up test PC with the required Arch packages and working Internet.
The following creates a separate home for the base starter, plugins and
log. A temporary home prevents accidental writes to the usual configuration
but does not isolate untrusted code from other files. Invalidate cached sudo
authorization first; do not run this as root.

```bash
cd ~/Projects/ArchCrafted
sudo -k
scratch=$(mktemp -d)
(
    set -Eeuo pipefail
    ROOT=$PWD
    export HOME="$scratch/home"
    mkdir -p "$HOME"
    unset XDG_CONFIG_HOME XDG_DATA_HOME XDG_STATE_HOME XDG_CACHE_HOME NVIM_APPNAME LAZY
    source modules/common.sh
    source modules/sources.sh
    source modules/lazyvim.sh
    LOG_FILE="$scratch/restore.log"
    starter=$(read_reviewed_commit sources/lazyvim-starter.commit)
    lazyvim_prepare "$scratch/starter" "$starter"
    lazyvim_install "$scratch/starter"
)
echo "Test files and log: $scratch"
```

Expect `Verified N locked LazyVim plugin checkouts.` and
`LazyVim restored the reviewed plugin commits`. Inspect the log for errors.
Open the temporary editor for the runtime check:

```bash
env -u XDG_CONFIG_HOME -u XDG_DATA_HOME -u XDG_STATE_HOME -u XDG_CACHE_HOME \
    -u NVIM_APPNAME -u LAZY HOME="$scratch/home" nvim
```

Check `:Lazy`, `:checkhealth`, text editing/saving, Markdown, Typst,
and the normal workflow. Close it, disconnect networking on the test PC and
open again using the same command. No repeated downloads or startup error
should be required for ordinary editing. Record Mason packages and parser
health separately. Retain the log until the test is accepted; remove the
temporary directory when finished. A full personal and vanilla installation
test still needs to verify first login and the offline Nord fallback.

## Intentional plugin updates

1. Use a spare machine or disposable test home with the **base** starter and
   current reviewed lock; take a snapshot or independent config backup.
2. Review the proposed plugin release notes, source changes and dependencies.
   Use `:Lazy check` and `:Lazy log` to inspect changes. Run `:Lazy update`
   only on that test editor when satisfied.
3. Check the new local lock against the tracked lock, review newly introduced
   plugins and actual revisions, and test runtime health (including offline).
   Record any changed Mason tools or Tree-sitter parsers.
4. Stage the candidate as `sources/lazyvim-lock.json` and review the diff.
   If changing the starter too, update `sources/lazyvim-starter.commit` in the
   same change. Run `bash tests/run.sh`, the native clean restore smoke test
   above, and the fresh-install acceptance checks before merging.
5. For the live personal editor, back up its own lock and settings before
   manual `:Lazy update`. Roll back its own lock with `:Lazy restore` when
   needed. Never overwrite a customized live lock with the base repository
   lock or rerun the fresh installer on a working desktop.

Avoid indefinitely freezing an old plugin set: schedule reviewed updates as
necessary for security and compatibility with rolling Arch packages.
