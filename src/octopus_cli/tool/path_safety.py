"""Helpers for safe filename sanitization and output path containment."""

import hashlib
from pathlib import Path
import re

_UNSAFE_CHARS_RE = re.compile(r'[\\/:*?"<>|\x00-\x1f\x7f]+')
_WINDOWS_RESERVED_NAMES = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}
_DEFAULT_MAX_FILENAME_BYTES = 200


def _truncate_utf8_filename(value: str, max_bytes: int) -> str:
    """Truncate a filename to fit within ``max_bytes`` UTF-8 bytes, preserving extension."""
    encoded = value.encode("utf-8")
    if len(encoded) <= max_bytes:
        return value

    p = Path(value)
    suffix = p.suffix
    suffix_bytes = suffix.encode("utf-8")
    if suffix and len(suffix_bytes) < max_bytes // 2:
        stem_budget = max_bytes - len(suffix_bytes)
        stem = p.stem.encode("utf-8")[:stem_budget].decode("utf-8", errors="ignore").rstrip(". ")
        if stem:
            return f"{stem}{suffix}"

    return encoded[:max_bytes].decode("utf-8", errors="ignore").rstrip(". ")


def sanitize_filename(
    name: str,
    fallback: str = "output",
    *,
    strip_dirs: bool = False,
    max_bytes: int = _DEFAULT_MAX_FILENAME_BYTES,
) -> str:
    """Return a filesystem-safe single filename without path traversal segments.

    Args:
        name: Raw name or filename from user input or remote source.
        fallback: Fallback name if sanitization leaves an empty or dot-only string.
        strip_dirs: If True, keep only the final path segment before sanitizing.
        max_bytes: Maximum UTF-8 byte length for the resulting filename.
    """
    value = str(name or "").strip()
    if strip_dirs:
        parts = [p for p in re.split(r"[\\/]+", value) if p]
        value = parts[-1] if parts else ""

    value = _UNSAFE_CHARS_RE.sub("_", value)
    if value in {".", ".."} or not value.strip("._ "):
        return fallback
    value = re.sub(r"\.{2,}", "_", value)
    value = re.sub(r"\s+", " ", value).strip().lstrip(".").rstrip(". ")

    if not value or value in {".", ".."}:
        return fallback

    base_stem = value.split(".", 1)[0].upper()
    if base_stem in _WINDOWS_RESERVED_NAMES:
        value = f"_{value}"

    if max_bytes > 0:
        value = _truncate_utf8_filename(value, max_bytes)
        if not value or value in {".", ".."}:
            return fallback

    return value


def safe_cache_filename(url: str, extension: str = "") -> str:
    """Build a deterministic, filesystem-safe SHA-256 cache filename for a URL."""
    digest = hashlib.sha256(str(url).encode("utf-8")).hexdigest()
    clean_ext = ""
    if extension:
        ext_body = re.sub(r"[^A-Za-z0-9]+", "", extension.lstrip("."))
        if ext_body:
            clean_ext = f".{ext_body.lower()}"
    return f"{digest}{clean_ext}"


def safe_output_path(
    base_dir: Path | str,
    filename: str,
    fallback: str = "output",
    *,
    strip_dirs: bool = False,
) -> Path:
    """Build an output path guaranteed to stay inside ``base_dir``."""
    base_path = Path(base_dir)
    resolved_base = base_path.resolve()
    clean_name = sanitize_filename(filename, fallback=fallback, strip_dirs=strip_dirs)
    candidate = (base_path / clean_name).resolve()
    if not candidate.is_relative_to(resolved_base):
        raise ValueError(f"Unsafe output path outside {resolved_base}: {filename!r}")
    return base_path / clean_name
