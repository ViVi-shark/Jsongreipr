"""Quote JSON strings and object names without changing their Unicode content."""

import re
from itertools import islice

_ASCII_CHARS = r'["\\\x00-\x1f\x7f-\U0010ffff]'
_ESCAPE_ASCII = re.compile(_ASCII_CHARS)
_ESCAPE_ASCII_RUN = re.compile(_ASCII_CHARS + _ASCII_CHARS + "*")
_ESCAPE_UNICODE = re.compile(r'["\\\x00-\x1f\ud800-\udfff]')
_ESCAPE_REMAINING = re.compile(r"[\x00-\x07\x0b\x0e-\x1f\ud800-\udfff]")
_SHORT = {
    "\\": r"\\",
    '"': r"\"",
    "\b": r"\b",
    "\f": r"\f",
    "\n": r"\n",
    "\r": r"\r",
    "\t": r"\t",
}
_CONTROL = {chr(point): f"\\u{point:04x}" for point in range(32)}
_CONTROL.update(_SHORT)
_TRANSLATE_UNICODE = str.maketrans(_CONTROL)
_TRANSLATE_ASCII = str.maketrans({**_CONTROL, "\x7f": r"\u007f"})
_SHORT_UNITS = {f"\\u{ord(char):04x}": replacement for char, replacement in _SHORT.items()}
_BULK_MIN_LENGTH = 32


def _escape_char(char: str) -> str:
    if char in _CONTROL:
        return _CONTROL[char]
    point = ord(char)
    if point <= 0xFFFF:
        return f"\\u{point:04x}"
    offset = point - 0x10000
    high = 0xD800 + (offset >> 10)
    low = 0xDC00 + (offset & 0x3FF)
    return f"\\u{high:04x}\\u{low:04x}"


def _escape(match: re.Match[str]) -> str:
    return _escape_char(match[0])


def _escape_ascii_runs(text: str) -> str:
    # Keep the cache local and bounded even for strings of distinct code points.
    cache: dict[str, str] = {}

    def cached_escape(char: str) -> str:
        escaped = cache.get(char)
        if escaped is None:
            escaped = _escape_char(char)
            if len(cache) < 256:
                cache[char] = escaped
        return escaped

    def escape_run(match: re.Match[str]) -> str:
        run = match[0]
        if len(run) < 8:
            if len(run) == 1:
                return cached_escape(run)
            return "".join(cached_escape(char) for char in run)
        # The run contains only characters requiring escapes. Encoding in UTF-16
        # preserves isolated surrogates and emits supplementary pairs in order.
        escaped = r"\u" + run.encode("utf-16-be", "surrogatepass").hex(" ", 2).replace(
            " ", r"\u"
        )
        # All temporary escapes are complete code units; shorten the seven
        # special forms without interpreting any of the original text again.
        for unit, replacement in _SHORT_UNITS.items():
            escaped = escaped.replace(unit, replacement)
        return escaped

    return _ESCAPE_ASCII_RUN.sub(escape_run, text)


def _escape_unicode(text: str) -> str:
    # Avoid repeated whole-string scans when only a few characters need escaping.
    matches = list(islice(_ESCAPE_UNICODE.finditer(text), 8))
    if not matches:
        return text
    if len(matches) < 8:
        parts: list[str] = []
        start = 0
        for match in matches:
            parts.extend((text[start : match.start()], _escape(match)))
            start = match.end()
        parts.append(text[start:])
        return "".join(parts)
    # Use the bulk path only when the common short escapes are present.
    if not any(match[0] in _SHORT for match in matches):
        return _ESCAPE_UNICODE.sub(_escape, text)
    # Escape existing backslashes before inserting any new ones.
    for char, replacement in _SHORT.items():
        text = text.replace(char, replacement)
    return _ESCAPE_REMAINING.sub(_escape, text)


def quote(text: str, *, ensure_ascii: bool) -> str:
    """Escape only matched characters, including raw surrogates in either mode."""
    # Do not invoke overridden str methods, including __len__, in subclasses.
    if type(text) is not str:
        text = str.__str__(text)
    if len(text) < _BULK_MIN_LENGTH:
        pattern = _ESCAPE_ASCII if ensure_ascii else _ESCAPE_UNICODE
        return '"' + pattern.sub(_escape, text) + '"'
    if text.isascii():
        table = _TRANSLATE_ASCII if ensure_ascii else _TRANSLATE_UNICODE
        return '"' + text.translate(table) + '"'
    if ensure_ascii:
        return '"' + _escape_ascii_runs(text) + '"'
    return '"' + _escape_unicode(text) + '"'
