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
