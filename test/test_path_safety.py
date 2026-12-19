"""Unit tests for filename sanitization, path containment, and security hardening."""

from pathlib import Path
from unittest.mock import patch

from octopus_cli.crawler.xports import XportsCrawler
from octopus_cli.tool.path_safety import safe_output_path, sanitize_filename


def test_sanitize_filename_strips_traversal_and_unsafe_chars():
    assert sanitize_filename("../../etc/passwd.pdf", strip_dirs=True) == "passwd.pdf"
    assert sanitize_filename(r"..\..\evil.pdf", strip_dirs=True) == "evil.pdf"
    assert sanitize_filename("114年 1/2 游泳賽") == "114年 1_2 游泳賽"
    assert sanitize_filename("..", fallback="safe") == "safe"
    assert sanitize_filename("...", fallback="safe") == "safe"
    assert sanitize_filename(".hidden.csv") == "hidden.csv"


def test_sanitize_filename_preserves_chinese_characters():
    assert sanitize_filename("114年中正盃成績") == "114年中正盃成績"


def test_safe_output_path_stays_within_base_dir(tmp_path):
    p1 = safe_output_path(tmp_path, "../../outside.pdf", strip_dirs=True)
    assert p1.resolve().is_relative_to(tmp_path.resolve())
    assert p1.name == "outside.pdf"

    p2 = safe_output_path(tmp_path, "/etc/passwd.pdf", strip_dirs=True)
    assert p2.resolve().is_relative_to(tmp_path.resolve())
    assert p2.name == "passwd.pdf"

    p3 = safe_output_path(tmp_path, "..\\..\\escape.csv")
    assert p3.resolve().is_relative_to(tmp_path.resolve())


def test_xports_does_not_write_debug_html_to_cwd(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    crawler = XportsCrawler("fake_sheet_id")

    class _FakeResp:
        text = "<html><body>no sheets here</body></html>"

        def raise_for_status(self):
            return None

    with patch.object(crawler.session, "get", return_value=_FakeResp()):
        sheets = crawler.fetch_sheets_info()

    assert sheets == []
    assert not (tmp_path / "debug_sheet.html").exists()
