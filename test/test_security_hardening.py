"""Offline security tests for path containment, URL allowlists, CSV safety, and download guards."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest
from bs4 import BeautifulSoup

from octopus_cli.crawler.ctsa import ctsa_soup_get_meet_link, ctsa_soup_parse_meet_events_table
from octopus_cli.crawler.ctsa_api import CTSAAPIHandler, Meet, download_meet_to_origin as ctsa_download_origin
from octopus_cli.crawler.ctsa_report_page import CTSAReportScorePage, EventMetadata
from octopus_cli.crawler.ctsa_team_api import team_report_fixture_name
from octopus_cli.crawler.kcsat import (
    Competition,
    Event,
    Level,
    download_meet_to_origin as kcsat_download_origin,
)
from octopus_cli.crawler.ntcs import NTCSAPIHandler
from octopus_cli.crawler.session_api import SessionAPIHandler
from octopus_cli.crawler.tp_sport_api import TPSportAPIHandler, tpsport_soup_parse_tournament_events_table
from octopus_cli.crawler.tp_sport_report_sign_page import TPSportReportSignPage
from octopus_cli.crawler.tpesa import TpesaPdfCrawler
from octopus_cli.crawler.tsa import TSAAPIHandler
from octopus_cli.crawler.tycs import TycsAPIHandler
from octopus_cli.crawler.xports import XportsCrawler
from octopus_cli.crawler.zmax import ZmaxDriveCrawler
from octopus_cli.ctsa_personal_report import build_pdf_options, group_data_by_items_events
from octopus_cli.tool.path_safety import safe_cache_filename, safe_output_path, sanitize_filename
from octopus_cli.tool.schema import safe_to_csv, sanitize_csv_cell, sanitize_csv_dataframe
from octopus_cli.tool.url_safety import validate_identifier, validate_local_asset_path, validate_url


# ---------------------------------------------------------------------------
# Path safety & containment
# ---------------------------------------------------------------------------


def test_sanitize_filename_handles_windows_reserved_and_length():
    assert sanitize_filename("CON") == "_CON"
    assert sanitize_filename("nul.csv") == "_nul.csv"
    assert sanitize_filename("com1.txt") == "_com1.txt"
    assert sanitize_filename("report.csv.  ") == "report.csv"

    long_cjk = "範例游泳錦標賽" * 20 + ".csv"
    sanitized = sanitize_filename(long_cjk, max_bytes=100)
    assert len(sanitized.encode("utf-8")) <= 100
    assert sanitized.endswith(".csv")


def test_session_cache_path_uses_sha256_and_stays_inside_cache_dir(tmp_path):
    handler = SessionAPIHandler("https://example.org", cache_dir=str(tmp_path))
    cache_path = handler._get_cache_path(r"https://example.org/..\..\evil?a=1&b=2", extension=".json")
    assert cache_path is not None
    resolved = Path(cache_path).resolve()
    assert resolved.is_relative_to(tmp_path.resolve())
    assert resolved.name == safe_cache_filename(r"https://example.org/..\..\evil?a=1&b=2", extension=".json")
    assert resolved.suffix == ".json"


def test_kcsat_download_meet_to_origin_blocks_path_traversal(tmp_path):
    handler = MagicMock()
    handler.base_url = "https://swim.kcsat.org"
    handler.get_levels.return_value = [Level(id=r"..\..\L1", name=r"..\..\evil_level")]
    handler.get_events.return_value = [Event(id="../E1", name=r"..\..\evil_event")]
    handler.get_results.return_value = pd.DataFrame(
        {"名次": ["1"], "比賽成績": ["00:30.00"], "運動員": ["=CMD()"], "泳隊名稱": ["範例國小"], "備註": [""]}
    )

    comp = Competition(id="../../C1", name=r"..\..\evil_meet")
    meet_dir = kcsat_download_origin(handler=handler, meet=comp, output_dir=tmp_path, verbose=False)

    assert meet_dir.resolve().is_relative_to(tmp_path.resolve())
    csv_files = list(tmp_path.rglob("results.csv"))
    assert len(csv_files) == 1
    assert csv_files[0].resolve().is_relative_to(tmp_path.resolve())
    # Formula payload must be neutralized when written to CSV
    written = csv_files[0].read_text(encoding="utf-8")
    assert "'=CMD()" in written


def test_ctsa_download_meet_to_origin_sanitizes_remote_eid_and_meet_id(tmp_path):
    handler = MagicMock()
    handler.get_meets.return_value = [Meet(id="../108", name="範例賽")]
    handler.get_meet_events_table.return_value = pd.DataFrame(
        {
            "賽程編號": [r"..\..\escape"],
            "成績報告": ["https://ctsa.utk.com.tw/CTSA/public/race/Report_Score.aspx?id=1"],
        }
    )

    fake_report = MagicMock()
    fake_report.html_content = "<html></html>"
    fake_report.metadata = EventMetadata(
        event_index="1",
        age_level=r"..\..\level",
        event_name=r"..\..\event",
    )
    fake_report.to_csv.side_effect = lambda p: Path(p).write_text("col\nok\n", encoding="utf-8")
    handler.fetch_report_score_page.return_value = fake_report

    meet_dir = ctsa_download_origin(handler=handler, meet_id="../108", output_dir=tmp_path, verbose=False)
    assert meet_dir.resolve().is_relative_to(tmp_path.resolve())
    for created in tmp_path.rglob("*"):
        assert created.resolve().is_relative_to(tmp_path.resolve())


def test_ctsa_team_fixture_name_sanitizes_ids():
    name = team_report_fixture_name(
        activity_id="../../108",
        team_id=r"..\..\1234",
        report_date="2025/09/28",
        page=1,
    )
    assert ".." not in name
    assert "/" not in name
    assert "\\" not in name


# ---------------------------------------------------------------------------
# URL validation & SSRF protection
# ---------------------------------------------------------------------------


def test_validate_url_enforces_scheme_host_and_no_credentials():
    assert validate_url("https://ctsa.utk.com.tw/CTSA/test", allowed_hosts=("ctsa.utk.com.tw",))
    assert validate_url("https://swim8.kcsat.org/score_search", allowed_hosts=(".kcsat.org",))

    with pytest.raises(ValueError):
        validate_url("http://ctsa.utk.com.tw/CTSA/test", allowed_hosts=("ctsa.utk.com.tw",))
    with pytest.raises(ValueError):
        validate_url("https://evil.example/CTSA/test", allowed_hosts=("ctsa.utk.com.tw",))
    with pytest.raises(ValueError):
        validate_url("https://user:pass@example.org/test", allowed_hosts=("example.org",))
    with pytest.raises(ValueError):
        validate_url("file:///etc/passwd", allowed_hosts=("ctsa.utk.com.tw",))


def test_ctsa_and_tpsport_parsers_drop_cross_origin_links():
    ctsa_html = """
    <html><body>
      <a href="https://evil.example/phish">賽事系統</a>
      <table id="ctl00_ContentPlaceHolder1_GridView1">
        <tr><th>賽程編號</th><th>競賽項目</th><th>成績報告</th></tr>
        <tr>
          <td>1</td>
          <td><a href="https://evil.example/event?rsid=99">50m</a></td>
          <td><a href="https://evil.example/Report_Score.aspx?id=99">報告</a></td>
        </tr>
      </table>
    </body></html>
    """
    soup = BeautifulSoup(ctsa_html, "lxml")
    assert ctsa_soup_get_meet_link(soup) is None
    df_ctsa = ctsa_soup_parse_meet_events_table(soup)
    assert df_ctsa.loc[0, "競賽項目url"] == ""
    assert df_ctsa.loc[0, "成績報告"] == ""

    tp_html = """
    <html><body>
      <table id="GridView1">
        <tr><th>賽程編號</th><th>競賽項目</th><th>成績報告</th></tr>
        <tr>
          <td>1</td>
          <td><a href="https://evil.example/ev">50m</a></td>
          <td><a href="https://evil.example/Report_Score.aspx?id=1">報告</a></td>
        </tr>
      </table>
    </body></html>
    """
    df_tp = tpsport_soup_parse_tournament_events_table(
        BeautifulSoup(tp_html, "lxml"),
        base_url="https://sport-tp.utk.com.tw/public/race/game_data.aspx",
    )
    assert df_tp.loc[0, "競賽項目url"] == ""
    assert df_tp.loc[0, "成績報告"] == ""


def test_ctsa_post_team_inquiry_blocks_cross_origin_form_action():
    handler = CTSAAPIHandler(request_delay=0.0)
    malicious_page = """
    <html><body>
      <form action="https://evil.example/steal">
        <input type="hidden" name="__VIEWSTATE" value="abc" />
      </form>
      <table id="ctl00_ContentPlaceHolder1_GV_Race">
        <tr><th>名次</th><th>姓名</th><th>單位</th><th>成績</th></tr>
        <tr><td>1</td><td>王範例</td><td>範例國小</td><td>30.00</td></tr>
        <tr><td colspan="4"><a href="javascript:__doPostBack('ctl00$ContentPlaceHolder1$GV_Race','Page$2')">2</a></td></tr>
      </table>
    </body></html>
    """
    with patch.object(handler, "_fetch_html_fixture_or_network", return_value=malicious_page):
        with pytest.raises(ValueError, match="Disallowed host"):
            handler.post_team_inquiry_results(
                "https://ctsa.utk.com.tw/CTSA/public/race/default.aspx?Activity_ID=1",
                {},
                max_pages=2,
            )


def test_report_page_from_url_and_handlers_reject_disallowed_hosts():
    with pytest.raises(ValueError):
        CTSAReportScorePage.from_url("https://evil.example/Report_Score.aspx?id=1")
    with pytest.raises(ValueError):
        TPSportReportSignPage.from_url("https://evil.example/Report_Sign.aspx?id=1")

    ctsa_handler = CTSAAPIHandler(request_delay=0.0)
    with pytest.raises(ValueError):
        ctsa_handler.fetch_report_score_page("https://evil.example/Report_Score.aspx?id=1")

    tp_handler = TPSportAPIHandler(request_delay=0.0)
    with pytest.raises(ValueError):
        tp_handler.fetch_report_score_page("https://evil.example/Report_Score.aspx?id=1")


def test_identifier_validation_on_crawlers():
    with pytest.raises(ValueError):
        NTCSAPIHandler(year="114/../../evil")
    with pytest.raises(ValueError):
        TycsAPIHandler(year="115", competition_id="../bad")
    with pytest.raises(ValueError):
        ZmaxDriveCrawler(folder_id="../bad")
    with pytest.raises(ValueError):
        XportsCrawler(spreadsheet_id="../bad")

    crawler = XportsCrawler(spreadsheet_id="valid_Sheet-123")
    with pytest.raises(ValueError):
        crawler.download_csv("123&evil=1")


# ---------------------------------------------------------------------------
# PDF download validation, size limits, timeouts & pagination caps
# ---------------------------------------------------------------------------


def test_tpesa_download_pdf_validates_host_header_and_size(tmp_path):
    crawler = TpesaPdfCrawler(timeout=15, max_pdf_bytes=32)

    # Disallowed host rejected before network
    with pytest.raises(ValueError, match="Disallowed host"):
        crawler.download_pdf("https://evil.example/file.pdf", tmp_path / "evil.pdf")

    # Non-PDF response rejected and partial file deleted
    bad_resp = MagicMock()
    bad_resp.iter_content.return_value = [b"<html>Not a PDF</html>"]
    out_bad = tmp_path / "bad.pdf"
    with patch.object(crawler.session, "get", return_value=bad_resp) as mock_get:
        with pytest.raises(ValueError, match="not a valid PDF"):
            crawler.download_pdf("https://www.tpesa.org.tw/result/test.pdf", out_bad)
        mock_get.assert_called_once_with("https://www.tpesa.org.tw/result/test.pdf", stream=True, timeout=15)
    assert not out_bad.exists()

    # Oversized PDF rejected and partial file deleted
    big_resp = MagicMock()
    big_resp.iter_content.return_value = [b"%PDF-1.4 " + b"A" * 100]
    out_big = tmp_path / "big.pdf"
    with patch.object(crawler.session, "get", return_value=big_resp):
        with pytest.raises(ValueError, match="maximum allowed size"):
            crawler.download_pdf("https://www.tpesa.org.tw/result/big.pdf", out_big)
    assert not out_big.exists()

    # Valid PDF succeeds
    ok_resp = MagicMock()
    ok_resp.iter_content.return_value = [b"%PDF-1.4\nbody"]
    out_ok = tmp_path / "ok.pdf"
    with patch.object(crawler.session, "get", return_value=ok_resp):
        crawler.download_pdf("https://www.tpesa.org.tw/result/ok.pdf", out_ok)
    assert out_ok.read_bytes() == b"%PDF-1.4\nbody"


def test_zmax_download_file_validates_id_header_and_size(tmp_path):
    crawler = ZmaxDriveCrawler(folder_id="1XgCEC46mqTEXf9sU0h4L-H_erh7A6c7U", timeout=20, max_pdf_bytes=32)

    with pytest.raises(ValueError, match="Invalid file_id"):
        crawler.download_file("bad/id", tmp_path / "out.pdf")

    html_resp = MagicMock()
    html_resp.iter_content.return_value = [b"<!DOCTYPE html><html>Virus scan warning</html>"]
    out_html = tmp_path / "warn.pdf"
    with patch.object(crawler.session, "get", return_value=html_resp) as mock_get:
        with pytest.raises(ValueError, match="not a valid PDF"):
            crawler.download_file("validFileId_1234567890", out_html)
        assert mock_get.call_args.kwargs["timeout"] == 20
    assert not out_html.exists()


def test_tsa_get_competitions_caps_pagination():
    handler = TSAAPIHandler(request_delay=0.0)
    page1 = """
    <html><body>
      <select id="JumpMenu"><option value="99999">Page 99999</option></select>
      <a href="history_detail.asp?id=1">Meet 1</a>
    </body></html>
    """
    other_page = '<html><body><a href="history_detail.asp?id=2">Meet 2</a></body></html>'
    calls = []

    def fake_fetch(url, **kwargs):
        calls.append(url)
        return page1 if url.endswith("/history.asp") else other_page

    with patch.object(handler, "fetch_html", side_effect=fake_fetch):
        comps = handler.get_competitions(max_pages=3)

    assert len(calls) == 3
    assert [c.id for c in comps] == ["1", "2"]


# ---------------------------------------------------------------------------
# CSV formula injection & personal report hardening
# ---------------------------------------------------------------------------


def test_csv_formula_sanitization_neutralizes_triggers_and_preserves_safe_values(tmp_path):
    assert sanitize_csv_cell("=CMD|' /C calc'!A0") == "'=CMD|' /C calc'!A0"
    assert sanitize_csv_cell("+1+1") == "'+1+1"
    assert sanitize_csv_cell("@SUM(1+1)") == "'@SUM(1+1)"
    assert sanitize_csv_cell("-1+1") == "'-1+1"
    assert sanitize_csv_cell("\t=1+1") == "'\t=1+1"
    assert sanitize_csv_cell("  =HYPERLINK(\"https://example.org\")") == "'  =HYPERLINK(\"https://example.org\")"

    # Safe values remain unchanged
    assert sanitize_csv_cell("---") == "---"
    assert sanitize_csv_cell("-") == "-"
    assert sanitize_csv_cell("王範例") == "王範例"
    assert sanitize_csv_cell("00:00:31.54") == "00:00:31.54"
    assert sanitize_csv_cell(42) == 42

    df = pd.DataFrame({"姓名": ["=1+1", "王範例"], "備註": ["---", "@SUM(A1)"]})
    out_csv = tmp_path / "safe.csv"
    safe_to_csv(df, out_csv, index=False, encoding="utf-8")
    loaded = pd.read_csv(out_csv)
    assert loaded.loc[0, "姓名"] == "'=1+1"
    assert loaded.loc[1, "姓名"] == "王範例"
    assert loaded.loc[0, "備註"] == "---"
    assert loaded.loc[1, "備註"] == "'@SUM(A1)"


def test_personal_report_hardening_options_assets_and_literal_name_matching():
    opts_no_assets = build_pdf_options()
    assert "disable-javascript" in opts_no_assets
    assert "disable-external-links" in opts_no_assets
    assert opts_no_assets["load-error-handling"] == "abort"
    assert "enable-local-file-access" not in opts_no_assets

    opts_with_css = build_pdf_options(report_css="report.css")
    assert "enable-local-file-access" in opts_with_css

    assert validate_local_asset_path("templates/report.html") == Path("templates/report.html")
    with pytest.raises(ValueError):
        validate_local_asset_path("https://evil.example/style.css")
    with pytest.raises(ValueError):
        validate_local_asset_path("file:///etc/passwd")
    with pytest.raises(ValueError):
        validate_local_asset_path("javascript:alert(1)")

    # Swimmer name with regex metacharacters must not raise re.error or match unrelated names
    df = pd.DataFrame(
        {
            "姓名": ["王(範例)[1]", "王範例"],
            "賽事": ["115範例賽", "115範例賽"],
            "項目": ["50公尺自由式", "50公尺自由式"],
            "比賽成績": ["00:00:31.54", "00:00:35.00"],
        }
    )
    pivot = group_data_by_items_events(df, "王(範例)[1]", ["50公尺自由式"], ["115範例賽"])
    assert pivot.loc["50公尺自由式", "115範例賽"] == "00:31.54"
