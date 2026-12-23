#!/usr/bin/env python3
"""Review official Arch news before a package upgrade; no privileged operations."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unicodedata
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

FEED = "https://archlinux.org/feeds/news/"
NEWS = "https://archlinux.org/news/"
MAX_BYTES = 512 * 1024


def clean_text(value):
    # Do not allow terminal control sequences or bidi overrides from remote XML.
    return " ".join(
        "".join(" " if unicodedata.category(c).startswith("C") else c for c in value).split()
    )


def parse_feed(data):
    if len(data) > MAX_BYTES:
        raise ValueError("news feed too large")
    xml = data.decode("utf-8")
    if "<!DOCTYPE" in xml.upper() or "<!ENTITY" in xml.upper():
        raise ValueError("unexpected XML declaration")
    root = ET.fromstring(xml)
    if root.tag != "rss":
        raise ValueError("unexpected news feed format")
    entries = []
    for item in root.findall("./channel/item"):
        title = clean_text(item.findtext("title", ""))
        link = item.findtext("link", "").strip()
        date = clean_text(item.findtext("pubDate", ""))
        parsed = urlsplit(link)
        if (not title or parsed.scheme != "https" or parsed.netloc != "archlinux.org"
                or not parsed.path.startswith("/news/") or clean_text(link) != link):
            raise ValueError("invalid news entry")
        # Include article text so corrections to an existing headline also
        # trigger review; do not print remote HTML or run its contents.
        description = item.findtext("description", "")
        entries.append((title, link, date, description))
    if not entries:
        raise ValueError("empty news feed")
    return entries


def fetch_news():
    result = subprocess.run(
        ["curl", "-q", "--fail", "--silent", "--show-error", "--location",
         "--proto", "=https", "--proto-redir", "=https", "--connect-timeout", "4",
         "--max-time", "10", "--max-filesize", str(MAX_BYTES), FEED],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=12,
    )
    return parse_feed(result.stdout)


def digest(entries):
    return hashlib.sha256(json.dumps(entries, ensure_ascii=True).encode("ascii")).hexdigest()


def reviewed(path, fingerprint):
    try:
        if path.is_symlink() or not path.is_file():
            return False
        with path.open(encoding="ascii") as handle:
            return handle.read(66) == fingerprint + "\n"
    except (OSError, UnicodeError):
        return False


def remember(path, fingerprint):
    # The state directory is private and validated by the existing updater.
    # Atomic replacement cannot follow a symlink placed at the target.
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="ascii", dir=path.parent, prefix=".arch-news-", delete=False
        ) as handle:
            temporary = Path(handle.name)
            handle.write(fingerprint + "\n")
        os.replace(temporary, path)
    except OSError:
        print("WARNING: Could not save news acknowledgement; next update will ask again.")
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def approve():
    try:
        return input("Have you reviewed the Arch news and any required manual steps? Continue [y/N]: ").strip().lower() in ("y", "yes")
    except EOFError:
        return False


def review(state):
    record = state / "arch-news-reviewed.sha256"
    try:
        entries = fetch_news()
    except (OSError, ValueError, ET.ParseError, subprocess.SubprocessError):
        # The user may separately check the official page; never silently
        # treat a failed fetch as no news or record it as a known feed.
        print(f"WARNING: Unable to retrieve official Arch news. Review {NEWS} manually.")
        return 0 if approve() else 1

    fingerprint = digest(entries)
    if reviewed(record, fingerprint):
        print(f"Arch news unchanged since last review. Latest: {entries[0][0]}")
        print(NEWS)
        return 0
    print(f"Arch Linux news — review any applicable manual interventions: {NEWS}")
    for title, link, date, _description in entries:
        print(f"  {title} ({date})")
        print(f"    {link}")
    print("The feed lists recent news only; check older announcements if you have not updated recently.")
    if not approve():
        return 1
    remember(record, fingerprint)
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2 or not sys.stdin.isatty():
        sys.exit("Review Arch news from an interactive terminal.")
    try:
        sys.exit(review(Path(sys.argv[1])))
    except KeyboardInterrupt:
        sys.exit(130)
