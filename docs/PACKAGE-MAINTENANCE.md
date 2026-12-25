# Package maintenance: PC and GitHub

This guide is for the maintainer. Most packages need no repository edits when
they update. The normal PC update installs current official and supported AUR
packages, and offers interactive upgrades for additional installed AUR packages. GitHub stores the package selection, custom recipes and configuration
that future installations use, not a mirror of Arch packages.

## 1. What needs maintenance?

| Component | Installed PC | GitHub source |
| --- | --- | --- |
| Official Arch packages | `bash install.sh --update` | `packages/*.txt` and `profiles/personal/packages/*.txt`; edit only for a selection or dependency change |
| Yay and managed AUR apps | Same updater | `modules/aur.sh`, `packages/aur.txt`, `profiles/personal/packages/aur.txt`; review allowlist when adding apps |
| Hyprland and Noctalia | Same updater | Config integration and dotfiles only if upstream changes require it |
| Custom Noctalia Greeter | Same updater when official version matches | Reviewed recipe, patches and version guard; see section 3 |
| Strata | Settings > Updates | Installer checks signed stable release metadata; review upstream verification/config changes, not each release number |
| LazyVim | `:Lazy update` after lockfile backup | `sources/lazyvim-starter.commit` for the starter, optional reviewed plugin lockfile; these affect new installs, not the live editor |
| Bibata and other pinned assets | Separate reviewed profile deployment | Review source identifiers and checksums before changing pins |
| R libraries, Zettui and portable personal dotfiles | Separate workflows | Not managed by ArchCrafted |

Check [Arch news](https://archlinux.org/news/) weekly and promptly for security
fixes. Review upstream [Hyprland](https://github.com/hyprwm/Hyprland/releases),
[Noctalia](https://github.com/noctalia-dev/noctalia-shell/releases) and
[Noctalia Greeter](https://github.com/noctalia-dev/noctalia-greeter/releases)
release notes when updating. Keep a tested checkout for the main PC. Never
hold back security fixes simply to preserve appearance.

## 2. Add or remove an application

On the test PC, start a maintenance branch from the intended tested baseline.

| File | Contents |
| --- | --- |
| `packages/base.txt` | Common command-line essentials and Git |
| `packages/desktop.txt` | Hyprland, Noctalia, greeter, audio, networking and desktop integration |
| `packages/apps.txt` | Common official applications (including gThumb, Celluloid, Baobab, btop and Zathura) and dependencies |
| `packages/aur.txt` | Required AUR applications (Brave) |
| `packages/security.txt` | Firewall and fingerprint packages |
| `profiles/personal/packages/official.txt` | Personal research, writing, fonts, tools and applications |
| `profiles/personal/packages/aur.txt` | Optional personal AUR applications |
| `profiles/personal/packages/desktop-required.txt` | Required personal desktop dependencies |
| `profiles/personal/packages/greeter-build.txt` | Custom greeter build dependencies |

Each manifest is plain text, one package name per line. Lines starting with `#`
are comments. Search the [official package database](https://archlinux.org/packages/)
first. For an official personal app, add its exact name to `official.txt`, then:

```bash
bash install.sh --plan --profile personal
bash tests/run.sh
git diff --check
```

Routine personal updates retain the full official upgrade, then compare
installed optional package versions with the synchronized repositories. Matching
versions avoid a separate optional download/install transaction. A single
read-only AUR RPC v5 lookup checks managed AUR targets; only exact installed
version matches skip Yay, and failed or incomplete metadata uses normal Yay
checks. Additional installed AUR packages with newer published versions are checked
separately and upgraded interactively without targeting managed packages or
the custom greeter. Fresh installs and standalone personal package installation
keep their existing transaction paths.

On a completed personal test installation, the normal updater installs new
personal official targets. Changes to core manifests are not automatically
reconciled by the updater: test those on a clean install and plan a separate
migration if needed. Removing a name does not uninstall a package. Review
reverse dependencies before removing packages manually. Do not automatically
remove every orphan or use partial Pacman upgrades.

For a new AUR app, review the recipe, sources, dependencies and licensing at
[aur.archlinux.org](https://aur.archlinux.org/). The supported AUR allowlist in
`modules/aur.sh` and tests must also be updated. Current AUR recipes run as the
normal user with access to the user's files; ArchCrafted clears cached sudo
credentials before building, but recipes are not vetted or sandboxed merely
because Yay is used. See [AUR maintenance](MAINTENANCE.md#2-aur-applications-and-yay).

## 3. Custom Noctalia Greeter

The greeter is the login screen; it is distinct from the Noctalia desktop shell.
ArchCrafted uses the official greeter on the vanilla profile. The personal
profile currently adds three patches:

- Square corners across built-in palettes.
- Immediate wallpaper changes when choosing a mapped palette at the greeter.
- Greeter-to-desktop theme and wallpaper handoff after password login.

The existing Shell-to-greeter synchronization also needs to continue working.
Keep using the upstream package where possible; remove local patches only when
native tests show upstream provides equivalent features.

### A. Check versions (read-only)

From the ArchCrafted checkout on the test PC:

```bash
pacman -Q noctalia-greeter
LC_ALL=C pacman -Si noctalia-greeter | grep '^Version'
grep '^GREETER_.*VERSION=' modules/greeter.sh
```

The first line shows the installed package. The second shows the version in
**locally synchronized** repository metadata, which may be stale; consult
[Arch's package listing](https://archlinux.org/packages/extra/x86_64/noctalia-greeter/)
for comparison. Do not refresh databases with `pacman -Sy` just to check.
The third command shows the version reviewed in the current checkout.

At the time of this guide, the checked-in recipe is based on official
`1.7.3-1`, with custom `1.7.3-1.2`. These are examples from the repository,
not promises about the latest release. Ordinary integer Arch pkgrel bumps
of the same reviewed upstream tag are supported: 1.7.3-2 becomes custom
1.7.3-2.2. Only the isolated build copy gets the derived pkgrel. Review the
Arch packaging changes (including dependency/flag/security fixes) even for
same-tag rebuilds: the fixed custom recipe still does not automatically
incorporate changes in Arch's PKGBUILD. Epochs and fractional releases are
deliberately unsupported pending review.

| Situation | What to do |
| --- | --- |
| Official version uses reviewed upstream tag and integer pkgrel | Run normal updater; custom greeter is rebuilt when its verified build fingerprint or integrity changes; unchanged builds are skipped. |
| Official upstream tag, epoch or fractional release differs | Allow official upgrade/fallback; review recipe before trying to restore custom appearance. |
| New version has equivalent upstream features | Test equivalence and plan removal of redundant patches. |
| Build or source verification fails | Stop and investigate; do not bypass signatures/checksums or force a downgrade. |

On a fresh personal install, unsupported versions or unavailable custom build
downloads lead to official fallback, with custom synchronization disabled.
A build or package write failure is not automatically recoverable. On update,
the official upgrade takes priority if the recipe is unsupported. Existing
user appearance settings are not automatically migrated when switching modes.
A later custom build alone does not prove that greeter provisioning or the
original installation record has been migrated; test that transition before
claiming full restoration. Do not simply edit the record or turn on sync to
make an acceptance check pass.

### B. Start a recipe update (test PC only)

Make a snapshot or verified independent backup. Ensure a working TTY. Use a
clean checkout of the intended development branch:

```bash
git status --short
git switch -c maintenance/greeter-rebase
```

Obtain the new official packaging source in a separate temporary directory
(do not overwrite our recipe). For example:

```bash
work=$(mktemp -d)
git clone https://gitlab.archlinux.org/archlinux/packaging/packages/noctalia-greeter.git "$work/official"
```

Review its Git history and choose the exact official packaging revision for
the package version in Arch. The packaging repository's default branch can be
ahead of the binary repository. Review the corresponding [upstream release](https://github.com/noctalia-dev/noctalia-greeter/releases)
and verified signer fingerprints independently. Compare the new official
recipe with the local recipe:

```bash
diff -u "$work/official/PKGBUILD" packages/custom/noctalia-greeter/PKGBUILD
```

A `diff` exit status of 1 here means differences were found, not a build
failure. The local recipe deliberately differs. Do not simply copy it over.

### C. Make the reviewed source changes

These are maintenance tasks, not commands to run blindly. Ask for a code review
if you are unfamiliar with patch rebasing or upstream signing.

| File or area | Required review |
| --- | --- |
| `packages/custom/noctalia-greeter/PKGBUILD` | New upstream version, dependencies, license, build/test/package functions, signed source and all integrity hashes |
| Three `*.patch` files in that directory | Rebase against the exact verified upstream tag, in the existing order; retain only needed changes |
| `modules/greeter.sh` | `GREETER_BASE_VERSION`, `GREETER_CUSTOM_VERSION`, supported version and isolated signer import |
| `profiles/personal/packages/greeter-build.txt` | New build dependencies, if any |
| `tests/run.sh`, greeter fixture tests and docs | Version examples, guards, new behavior and relevant assumptions |

Use the official recipe as a reference, keep the custom handoff helper and
upstream tests as needed, and choose a custom package release greater than the
official release of the same upstream version. For example, verify ordering
with `vercmp CUSTOM OFFICIAL` using the actual versions; expect a positive
result. Also verify that the proposed build cannot downgrade the installed
package. Keep the exact version guard; do not broaden it to untested versions.

The current build requires a signed upstream Git tag and SHA-256 integrity
checks. Verify the source digest against trusted upstream packaging and review
local patch hashes in their declared order. `sha256sum` can calculate local
patch hashes, but a new hash alone does not establish trust. `makepkg --verifysource`
checks the recipe sources; it must be run only after reviewing the recipe and
with the independently verified signing key available. Do not use `SKIP`,
`--skipinteg`, `--skippgpcheck` or run makepkg as root. If the signer changes,
review the isolated build's import and full-fingerprint checks too. See the
[PKGBUILD manual](https://man.archlinux.org/man/PKGBUILD.5.en) and
[makepkg manual](https://man.archlinux.org/man/makepkg.8.en).

### D. Test before publishing

Run from the repository root:

```bash
bash tests/run.sh
python3 tests/test-personal-greeter.py
python3 tests/test-greeter-theme-handoff.py
git diff --check
```

On a completed personal **test** installation, run `bash install.sh --update`.
The normal workflow uses its existing isolated build account, verifies sources,
runs upstream tests and installs the reviewed package. Read the output. Reboot
only after a successful update. Verify the installed version with
`pacman -Q noctalia-greeter` and run `bash tests/acceptance.sh`.

Manually verify password login and TTY access, all palettes, square corners,
wallpaper mapping, Shell-to-greeter and greeter-to-Shell handoff, normal theme
changes after login, no failed services and no leftover build account. Test a
fresh personal install and the official fallback path on disposable systems.
If testing the transition from fallback to custom, verify actual provisioning
and authorization as well as the installed package. Record any limitations;
there is not yet an automatic migration guarantee.

### E. Publish the recipe for future installations

Review `git diff`, stage only intended recipe, guard, dependency, test and doc
changes, then commit and push the maintenance branch. Open a pull request
into the intended integration branch and confirm GitHub Actions passes.
Record the exact commit and native results. Merge only after review and test.
Other PCs pull that tested revision and run the normal updater; fresh installs
use its recipe automatically. Do not commit build directories, package
archives, signing secrets, machine logs or your personal keyring.

If an upstream release arrives before the patch is ready, leave the official
package installed temporarily. Loss of custom appearance is preferable to
holding back system security fixes. See [greeter maintenance and recovery](INSTALLATION.md#personal-greeter-package-maintenance).

## 4. Routine maintenance calendar

| Frequency | PC | GitHub |
| --- | --- | --- |
| Weekly / security alert | Review Arch news, back up, update, reboot/check when needed | Review upstream changes; no version-bump commit for ordinary packages |
| New greeter version | Test official fallback and reviewed build on test PC | Review/rebase recipe, patches, guards, tests and docs |
| Desktop change | Test login, suspend, monitor, shortcuts and application launch | Update only affected configuration, tests and documentation |
| New release | Test exact revision on fresh Arch and verify recovery | Green CI, review changes, record evidence, tag only according to release gates |

No extra update daemon, unattended package bot or custom package repository is
needed. This guide defines a manual maintenance workflow; it does not automate
rebasing patches or promise future compatibility.
