"""Quote JSON strings and object names without changing their Unicode content."""

import re

_ESCAPE_ASCII = re.compile(r'["\\\x00-\x1f\x7f-\U0010ffff]')
_ESCAPE_UNICODE = re.compile(r'["\\\x00-\x1f\ud800-\udfff]')
_SHORT = {
    '"': r"\"",
    "\\": r"\\",
    "\b": r"\b",
    "\f": r"\f",
    "\n": r"\n",
    "\r": r"\r",
    "\t": r"\t",
}


def _escape(match: re.Match[str]) -> str:
    char = match[0]
    if char in _SHORT:
        return _SHORT[char]
    point = ord(char)
    if point <= 0xFFFF:
        return f"\\u{point:04x}"
    offset = point - 0x10000
    high = 0xD800 + (offset >> 10)
    low = 0xDC00 + (offset & 0x3FF)
    return f"\\u{high:04x}\\u{low:04x}"


def quote(text: str, *, ensure_ascii: bool) -> str:
    """Escape only matched characters, including raw surrogates in either mode."""
    pattern = _ESCAPE_ASCII if ensure_ascii else _ESCAPE_UNICODE
    return '"' + pattern.sub(_escape, text) + '"'
