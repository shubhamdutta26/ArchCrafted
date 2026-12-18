# Licensing and third-party asset review

The root [MIT License](../LICENSE) applies to original ArchCrafted contributions
whose copyright holders have authorized that license. It is not a blanket
license for third-party materials or a grant of rights the contributors do not
hold. Preserve upstream notices and terms. Installed packages keep their own
licenses. ArchCrafted is an independent installer, not an official Arch Linux,
Hyprland or Noctalia project.

## What this means for you

MIT permits use, modification and redistribution of covered code, including
commercial use, while requiring retention of the copyright and permission
notices. The software is provided without warranty. A license does not require
you to offer technical support. Before committing the license, the maintainer
must verify the copyright line and authorization from any other rights holders.

## Third-party review inventory

| Material | Source / status | Required action |
| --- | --- | --- |
| Custom Noctalia Greeter patches under `packages/custom/noctalia-greeter/` | [Upstream repository](https://github.com/noctalia-dev/noctalia-greeter) identifies MIT; exact v1.7.3 notice not independently verified | Check the pinned tag, preserve its exact license/copyright notices and check patch context for copied material. |
| Arch-derived `PKGBUILD` in the same directory | [Arch package source policy](https://archlinux.org/news/providing-a-license-for-package-sources/) generally uses 0BSD; exact copied recipe revision not verified | Identify the original packaging revision and retain required notices and license text. Package `license=('MIT')` describes the built software, not necessarily the recipe. |
| Hyprland and Noctalia-derived configuration templates, test fixtures and any copied snippets | See [sources](SOURCES.md); exact provenance needs review | Check origin and revision, preserve any required license text and notices. |
| Installed Arch/AUR packages, LazyVim, Strata, Bibata and fonts | Downloaded separately; respective upstream terms apply | Retain notices, check exact version and licensing before bundling or redistributing any binaries or assets. |

Do not infer permission from a project's name, from a downloaded image or from
its availability on a public site. Review all other copied material as well.

## Bundled wallpapers — unresolved

Maintainer decision (December 18, 2026): keep the existing six images and
fresh-install appearance unchanged while verifying their rights. This is
not approval to distribute them. All six remain open publication blockers;
do not publish new archives or publicly redistribute unresolved images until
resolved. Keep development changes local/private until the publication
review is complete.

These six files are currently present in the repository. Neither their names
nor a color-theme name establish redistribution permission.

| Path | Creator/source/license |
| --- | --- |
| `wallpapers/catpuccin/space.png` | Unverified |
| `wallpapers/catpuccin/waves.webp` | Unverified |
| `wallpapers/gruvbox/canopy.jpg` | Unverified |
| `wallpapers/gruvbox/gruvbox_astro.jpg` | Unverified |
| `wallpapers/nord/astronaut.png` | Unverified; initial default |
| `wallpapers/nord/ign_lighthouse.webp` | Unverified |

For each image, record its original source URL, creator, exact license or
written permission, whether modifications are allowed, and any required
attribution. Retain the original notice; conversion to WebP does not change the
rights. If provenance or redistribution permission cannot be established,
replace it with an original or verifiably redistributable image (or keep it only
in a private local wallpaper collection). Test wallpaper paths and greeter
handoff after replacement. Do not delete the working PC's personal wallpapers.

The repository is already public. Address unresolved redistribution rights in
that public tree promptly, including earlier published copies as appropriate.
Removing a file from the latest commit does not erase it from Git history.
Do not rewrite shared history casually; seek guidance if removal is needed.

### How to review one image (no coding required)

1. Locate the **original creator's** page, not just a wallpaper repost or
   download mirror. Record the source URL and artist/copyright holder.
2. Find the exact license or obtain explicit written permission to
   redistribute the image alongside ArchCrafted. Confirm that the license
   covers any modifications/conversion used here and the intended distribution.
   A statement allowing personal desktop use is not enough.
3. Record the license name/version and link (or privately retain written
   permission), required attribution, changes and review date in the record
   template below. Save the attribution/notice with the distributable image as required.
   Record the SHA-256 of the exact tracked file, not a similar-looking image:

   ```bash
   cd ~/Projects/ArchCrafted
   sha256sum wallpapers/catpuccin/* wallpapers/gruvbox/* wallpapers/nord/*
   ```

4. If unsure, leave status **unverified**. If no permission can be established,
   keep it in a private local wallpaper collection instead and replace or
   remove it from the distributable source after testing the affected paths.
   Never delete installed personal wallpapers just to change the repo.

For each image, add one entry (replace placeholders only after review):

```text
File:
SHA-256:
Creator / rights holder:
Original source URL:
Exact license or permission / URL:
Redistribution and modifications permitted:
Required attribution / notice and where retained:
Reviewed on:
Status: unverified / verified for distribution / removed from distributable tree
```

A hash identifies bytes but does not establish ownership or permission.
For future wallpaper additions, fill in the same record before committing.

## Review the original repository history locally

The AC-14 audit copy is an imported snapshot with audit patch commits, not
the original complete Git history. On your own checkout, inspect what is
tracked and what has occurred historically before publishing:

```bash
cd ~/Projects/ArchCrafted
git status --short
git ls-files
git log --all --oneline -- wallpapers packages/custom/noctalia-greeter
git log --all --format= --name-only | sort -u
```

Look for passwords, tokens, keyrings, private keys, private paths or personal
settings/captures, and copied assets/source without permission. Review
earlier branches/tags and actual upstream recipe/config revisions;
`git ls-files` alone cannot reveal deleted confidential files or licenses.
As an optional pre-publication check, use
[Gitleaks](https://github.com/gitleaks/gitleaks) on the development PC
(follow its installation documentation, not a random remote script):

```bash
gitleaks git --redact=100 --log-opts="--all" .
```

Check the installed version's help if flags differ. This scans reachable
Git history for common secret patterns, not every possible private detail,
unreachable object, asset right or legal obligation. Keep all findings
local even when output is redacted; inspect changes before committing too.
If a real secret has been published, revoke/rotate it promptly; do not merely
delete the latest file. If history needs removal, coordinate with repository
collaborators and hosting support instead of blindly force-pushing. A scan is
not a warranty and no scan is installed into the desktop.

## Before a public tag or release archive

- [ ] Confirm the copyright holders have approved the MIT license for original contributions.
- [ ] Verify the exact third-party recipe, patches and configuration sources and retain required notices.
- [ ] Record rights and attribution for each bundled image or remove/replace unverified assets from the distributable tree.
- [ ] Review other bundled content and Git history for rights and private information.
- [ ] Complete the appropriate [release acceptance](RELEASE.md) and verify the archive contents.

The release archive is made with `git archive`; it includes tracked wallpapers.
A signed archive proves integrity and authenticity, not redistribution rights.
Do not publish a candidate or stable archive with unresolved rights. These
checks are maintainer review requirements, not automatically certified by CI.
