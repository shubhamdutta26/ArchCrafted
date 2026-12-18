#!/usr/bin/env python3
"""Offline guard for local documentation links and current release labels."""
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]


def prose(path):
    # Ignore fenced code examples; check normal inline Markdown links only.
    return re.sub(r"^\s*```[^\n]*\n.*?^ *```[^\n]*", "", path.read_text(),
                  flags=re.M | re.S)


def headings(path):
    # GitHub-style heading IDs, including repeated headings.
    seen = {}
    for heading in re.findall(r"^#{1,6} +(.+?)\s*#*$", prose(path), re.M):
        slug = re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")
        count = seen.get(slug, 0)
        seen[slug] = count + 1
        yield slug if not count else f"{slug}-{count}"


def main():
    files = sorted({*ROOT.glob("*.md"), *(ROOT / "docs").glob("*.md"),
                    *(ROOT / "profiles").rglob("*.md")})
    errors = []
    for path in files:
        for match in re.finditer(r"\[[^\n\]]+\]\(([^\s)]+)\)", prose(path)):
            url = urlsplit(match[1])
            if url.scheme or url.netloc:
                continue
            target = (path.parent / unquote(url.path)).resolve() if url.path else path
            if not target.is_relative_to(ROOT) or not target.exists():
                errors.append(f"{path.relative_to(ROOT)}: missing local link {match[1]}")
            elif url.fragment and target.is_file() and target.suffix == ".md":
                if unquote(url.fragment) not in set(headings(target)):
                    errors.append(f"{path.relative_to(ROOT)}: missing heading {match[1]}")

    version = (ROOT / "VERSION").read_text().strip()
    for name, label in (("README.md", f"**v{version}**"),
                        ("docs/RELEASE.md", f"# ArchCrafted v{version} release readiness"),
                        ("CHANGELOG.md", f"## {version}")):
        data = (ROOT / name).read_text()
        if not (label in data if name == "README.md" else label in data.splitlines()):
            errors.append(f"{name}: missing current VERSION label {label!r}")
    if errors:
        raise SystemExit("\n".join(errors))
    print(f"PASS: local documentation links and VERSION labels ({len(files)} documents)")


if __name__ == "__main__":
    main()
