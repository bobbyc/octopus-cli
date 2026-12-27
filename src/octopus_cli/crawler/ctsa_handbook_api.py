from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional
from urllib.parse import urlparse

from octopus_cli.tool.path_safety import safe_output_path
from octopus_cli.tool.url_safety import validate_url
from .session_api import SessionAPIHandler


__all__ = [
    "CTSAHandbookAPIHandler",
    "handbook_fixture_name",
]


def handbook_fixture_name(*, url: str, page: int) -> str:
    """Create a stable, filesystem-safe fixture name for a handbook page fetch."""
    h = hashlib.sha256(url.encode("utf-8")).hexdigest()[:12]
    return f"handbook_{h}_page_{page}.html"


@dataclass(frozen=True)
class FetchSpec:
    url: str
    fixture_name: str
    method: str = "GET"
    form_data: Optional[Dict[str, str]] = None


class CTSAHandbookAPIHandler(SessionAPIHandler):
    """Fixture-first HTML fetcher for CTSA handbook-style pages.

    This is intentionally small and generic: it fetches arbitrary URLs via GET/POST
    and caches HTML using stable fixture names.

    Resolution order:
    1) `fixture_dir/<fixture_name>` if provided
    2) `cache_dir/<fixture_name>` if provided
    3) Live network via SessionAPIHandler
    """

    def __init__(
        self,
        *,
        base_url: str = "https://ctsa.utk.com.tw",
        cache_dir: Optional[str] = None,
        fixture_dir: Optional[str] = None,
    ):
        super().__init__(base_url=base_url.rstrip("/"), init_url=None, cache_dir=cache_dir)
        self.fixture_dir = Path(fixture_dir) if fixture_dir else None
        self._cache_path = Path(cache_dir) if cache_dir else None
        host = urlparse(self.base_url).hostname
        self._allowed_hosts = (host,) if host else ("ctsa.utk.com.tw",)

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

        target_url = validate_url(spec.url, allowed_hosts=self._allowed_hosts, allowed_schemes=("https",))

        if spec.method.upper() == "POST":
            if spec.form_data is None:
                raise ValueError("POST requires form_data")
            html = self.post_form_html(target_url, data=spec.form_data)
        else:
            html = self.fetch_html(target_url)

        self._write_cache_html(spec.fixture_name, html)
        return html
