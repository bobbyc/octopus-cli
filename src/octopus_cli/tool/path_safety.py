"""Helpers for safe filename sanitization and output path containment."""

from pathlib import Path
import re

_UNSAFE_CHARS_RE = re.compile(r'[\\/:*?"<>|\x00-\x1f]+')


def sanitize_filename(name: str, fallback: str = "output", *, strip_dirs: bool = False) -> str:
    """Return a filesystem-safe single filename without path traversal segments.

    Args:
        name: Raw name or filename from user input or remote source.
        fallback: Fallback name if sanitization leaves an empty or dot-only string.
        strip_dirs: If True, keep only the final path segment before sanitizing.
    """
    value = str(name or "").strip()
    if strip_dirs:
        parts = [p for p in re.split(r"[\\/]+", value) if p]
        value = parts[-1] if parts else ""

    value = _UNSAFE_CHARS_RE.sub("_", value)
    if value in {".", ".."} or not value.strip("._ "):
        return fallback
    value = re.sub(r"\.{2,}", "_", value)
    value = re.sub(r"\s+", " ", value).strip().lstrip(".")

    if not value or value in {".", ".."}:
        return fallback
    return value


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
