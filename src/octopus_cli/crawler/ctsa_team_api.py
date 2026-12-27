from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional
from urllib.parse import urlencode

from octopus_cli.tool.path_safety import safe_output_path, sanitize_filename
from octopus_cli.tool.url_safety import validate_url
from .session_api import SessionAPIHandler


CTSA_TEAM_REPORT_BASE_URL = "https://ctsa.utk.com.tw/CTSA/public/race/default.aspx"
CTSA_ALLOWED_HOSTS = ("ctsa.utk.com.tw",)


@dataclass(frozen=True)
class FetchSpec:
    url: str
    fixture_name: str
    method: str = "GET"
    form_data: Optional[Dict[str, str]] = None


def _sanitize_date(date_str: str) -> str:
    # Accept formats like 2025/09/28 or 2025-09-28
    digits = re.sub(r"\D", "", date_str)
    return digits or "unknown"


def team_report_fixture_name(*, activity_id: str, team_id: str, report_date: str, page: int) -> str:
    safe_date = _sanitize_date(report_date)
    safe_activity = sanitize_filename(str(activity_id), fallback="activity", strip_dirs=True)
    safe_team = sanitize_filename(str(team_id), fallback="team", strip_dirs=True)
    return f"team_report_activity_{safe_activity}_team_{safe_team}_date_{safe_date}_page_{page}.html"


def build_url_with_params(url: str, params: Dict[str, str]) -> str:
    qs = urlencode(params)
    return f"{url}?{qs}" if qs else url


class CTSATeamReportAPIHandler(SessionAPIHandler):
    """Fixture-first fetcher for CTSA team report pages.

    This endpoint is an ASP.NET page that supports pagination via POST back.

    Fixture resolution order:
    1) fixture_dir/<fixture_name>
    2) cache_dir/<fixture_name>
    3) network
    """

    def __init__(self, *, cache_dir: Optional[str] = None, fixture_dir: Optional[str] = None):
        super().__init__(base_url="https://ctsa.utk.com.tw", init_url=CTSA_TEAM_REPORT_BASE_URL, cache_dir=None)
        self.fixture_dir = Path(fixture_dir) if fixture_dir else None
        self._cache_path = Path(cache_dir) if cache_dir else None

    def _read_text_file(self, path: Path) -> Optional[str]:
        if not path.exists():
            return None
        return path.read_text(encoding="utf-8", errors="ignore")

    def _read_fixture_html(self, fixture_name: str) -> Optional[str]:
        if not self.fixture_dir:
            return None
        return self._read_text_file(safe_output_path(self.fixture_dir, fixture_name, fallback="fixture.html"))

    def _read_cache_html(self, cache_name: str) -> Optional[str]:
        if not self._cache_path:
            return None
        return self._read_text_file(safe_output_path(self._cache_path, cache_name, fallback="cache.html"))

    def _write_cache_html(self, cache_name: str, html: str) -> None:
        if not self._cache_path:
            return
        self._cache_path.mkdir(parents=True, exist_ok=True)
        safe_output_path(self._cache_path, cache_name, fallback="cache.html").write_text(html, encoding="utf-8")

    def fetch_html_fixture_or_network(self, spec: FetchSpec) -> str:
        fixture_html = self._read_fixture_html(spec.fixture_name)
        if fixture_html is not None:
            return fixture_html

        cache_html = self._read_cache_html(spec.fixture_name)
        if cache_html is not None:
            return cache_html

        target_url = validate_url(spec.url, allowed_hosts=CTSA_ALLOWED_HOSTS, allowed_schemes=("https",))

        if spec.method.upper() == "POST":
            if spec.form_data is None:
                raise ValueError("POST requires form_data")
            html = self.post_form_html(target_url, data=spec.form_data)
        else:
            html = self.fetch_html(target_url)

        self._write_cache_html(spec.fixture_name, html)
        return html
