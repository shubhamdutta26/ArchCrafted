#!/usr/bin/env python3
"""Offline news review tests; no curl requests, real state or package writes."""
import contextlib
import importlib.util
import io
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("review_news", ROOT / "scripts/review-arch-news.py")
NEWS = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(NEWS)

FEED = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel>
  <title>Arch Linux News</title>
  <item><title>Read this update</title>
    <link>https://archlinux.org/news/review-this/</link>
    <pubDate>Thu, 17 Dec 2026 15:00:00 +0000</pubDate>
    <description>&lt;p&gt;Manual steps&lt;/p&gt;</description>
  </item>
  <item><title>Previous news</title><link>https://archlinux.org/news/previous/</link></item>
</channel></rss>"""


class NewsReviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.state = Path(self.tmp.name)
        self.record = self.state / "arch-news-reviewed.sha256"
        self.entries = NEWS.parse_feed(FEED)

    def review(self, entries=None, answer="y", failure=None):
        with patch.object(NEWS, "fetch_news", return_value=entries or self.entries, side_effect=failure), \
                patch("builtins.input", return_value=answer) as prompt, \
                contextlib.redirect_stdout(io.StringIO()) as output:
            status = NEWS.review(self.state)
        return status, prompt.call_count, output.getvalue()

    def test_new_feed_declined_or_accepted(self):
        self.assertEqual(self.review(answer="n")[:2], (1, 1))
        self.assertFalse(self.record.exists())
        status, prompts, output = self.review()
        self.assertEqual((status, prompts), (0, 1))
        self.assertIn("https://archlinux.org/news/review-this/", output)
        self.assertIn("Previous news", output)
        self.assertNotIn("<p>", output)
        self.assertEqual(self.record.read_text().strip(), NEWS.digest(self.entries))
        self.assertEqual(self.record.stat().st_mode & 0o777, 0o600)

    def test_unchanged_and_article_correction(self):
        self.review()
        original = self.record.read_text()
        status, prompts, output = self.review(answer="n")
        self.assertEqual((status, prompts), (0, 0))
        self.assertIn("unchanged", output)
        changed = NEWS.parse_feed(FEED.replace(b"Manual steps", b"Corrected manual steps"))
        self.assertEqual(self.review(changed, answer="n")[:2], (1, 1))
        self.assertEqual(self.record.read_text(), original)
        self.assertEqual(self.review(changed)[:2], (0, 1))
        self.assertNotEqual(self.record.read_text(), original)

    def test_fetch_failure_requires_explicit_manual_review(self):
        self.review()
        original = self.record.read_text()
        failure = subprocess.TimeoutExpired("curl", 10)
        self.assertEqual(self.review(answer="n", failure=failure)[:2], (1, 1))
        status, prompts, output = self.review(failure=failure)
        self.assertEqual((status, prompts), (0, 1))
        self.assertIn("manually", output)
        self.assertEqual(self.record.read_text(), original)
        self.record.unlink()
        self.assertEqual(self.review(failure=failure)[:2], (0, 1))
        self.assertFalse(self.record.exists())

    def test_eof_is_not_approval(self):
        with patch.object(NEWS, "fetch_news", return_value=self.entries), \
                patch("builtins.input", side_effect=EOFError), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(NEWS.review(self.state), 1)
        self.assertFalse(self.record.exists())

    def test_corrupt_and_symlinked_record_do_not_skip_review(self):
        self.record.write_text("invalid")
        self.assertEqual(self.review(answer="n")[:2], (1, 1))
        self.record.unlink()
        other = self.state / "other"
        other.write_text(NEWS.digest(self.entries) + "\n")
        self.record.symlink_to(other)
        self.assertEqual(self.review()[:2], (0, 1))
        self.assertFalse(self.record.is_symlink())
        self.assertEqual(other.read_text(), NEWS.digest(self.entries) + "\n")

    def test_invalid_feed_never_treated_as_no_news(self):
        for data in (
            b"<rss><channel /></rss>",
            b"<html/>",
            b"<rss>",
            b"<!DOCTYPE rss><rss/>",
            FEED.replace(b"archlinux.org/news/review-this", b"example.com/news/review-this"),
            b"x" * (NEWS.MAX_BYTES + 1),
        ):
            with self.subTest(data=data[:60]), self.assertRaises((ValueError, NEWS.ET.ParseError)):
                NEWS.parse_feed(data)
        self.assertNotIn("\u202e", NEWS.clean_text("Hello\u202e there"))
        self.assertNotIn("\x1b", NEWS.clean_text("Test\x1b[31m"))

    def test_fetch_is_bounded_and_uses_official_https(self):
        result = subprocess.CompletedProcess([], 0, FEED, b"")
        with patch.object(NEWS.subprocess, "run", return_value=result) as run:
            self.assertEqual(NEWS.fetch_news(), self.entries)
        args, kwargs = run.call_args
        self.assertEqual(args[0][-1], NEWS.FEED)
        self.assertIn("--max-filesize", args[0])
        self.assertIn("--proto-redir", args[0])
        self.assertTrue(kwargs["check"])
        self.assertEqual(kwargs["timeout"], 12)


if __name__ == "__main__":
    unittest.main()
