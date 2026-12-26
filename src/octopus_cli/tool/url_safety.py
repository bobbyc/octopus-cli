"""Helpers for URL allowlist validation, identifier validation, and local asset checks."""

from __future__ import annotations

from pathlib import Path
import re
from typing import Iterable
from urllib.parse import urlparse

_CONTROL_CHAR_RE = re.compile(r"[\x00-\x1f\x7f]")
_URL_SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")


def validate_url(
    url: str,
    *,
    allowed_hosts: Iterable[str],
    allowed_schemes: Iterable[str] = ("https",),
) -> str:
    """Validate that ``url`` uses an allowed scheme and hostname without userinfo.

    Args:
        url: URL string to validate.
        allowed_hosts: Allowed exact hostnames (e.g. ``"ctsa.utk.com.tw"``) or
            subdomain suffixes prefixed with a dot (e.g. ``".kcsat.org"``).
        allowed_schemes: Allowed URL schemes (lowercase), defaulting to ``("https",)``.

    Returns:
        Stripped URL string when valid.

    Raises:
        ValueError: If the URL is malformed, uses a disallowed scheme/host, or contains
            control characters or embedded credentials.
    """
    raw = str(url or "").strip()
    if not raw or _CONTROL_CHAR_RE.search(raw):
        raise ValueError(f"Invalid URL: {url!r}")

    parsed = urlparse(raw)
    scheme = (parsed.scheme or "").lower()
    schemes = {s.lower() for s in allowed_schemes}
    if scheme not in schemes:
        raise ValueError(f"Disallowed URL scheme {scheme!r} in {raw!r}")

    if parsed.username is not None or parsed.password is not None:
        raise ValueError(f"Credentials are not allowed in URL: {raw!r}")

    hostname = (parsed.hostname or "").lower()
    if not hostname:
        raise ValueError(f"Missing hostname in URL: {raw!r}")

    normalized_hosts = [h.lower().strip() for h in allowed_hosts if h and h.strip()]
    matched = False
    for allowed in normalized_hosts:
        if allowed.startswith("."):
            if hostname == allowed[1:] or hostname.endswith(allowed):
                matched = True
                break
        elif hostname == allowed:
            matched = True
            break

    if not matched:
        raise ValueError(f"Disallowed host {hostname!r} in URL: {raw!r}")

    return raw


def validate_identifier(
    value: str | int,
    *,
    pattern: str = r"[A-Za-z0-9_-]+",
    name: str = "identifier",
) -> str:
    """Validate an identifier token against an anchored regex pattern."""
    text = str(value).strip()
    if not text or not re.fullmatch(pattern, text):
        raise ValueError(f"Invalid {name}: {value!r}")
    return text


def validate_local_asset_path(path_value: str, *, field_name: str = "asset") -> Path:
    """Ensure a configured template/CSS/image asset is a local path rather than a URL."""
    raw = str(path_value or "").strip()
    if not raw or _CONTROL_CHAR_RE.search(raw):
        raise ValueError(f"Invalid {field_name} path: {path_value!r}")
    if raw.startswith("//") or _URL_SCHEME_RE.match(raw):
        # Allow Windows drive letter paths like C:\path\file.css
        if not re.match(r"^[A-Za-z]:[\\/]", raw):
            raise ValueError(f"Remote or URI scheme not allowed for {field_name}: {path_value!r}")
    return Path(raw)
