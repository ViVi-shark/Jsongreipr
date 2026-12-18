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
_SHORT_UNITS = tuple(
    (char, f"\\u{ord(char):04x}", replacement) for char, replacement in _SHORT.items()
)
_BULK_MIN_LENGTH = 32
_FRAGMENT_MIN_LENGTH = 1024
_FRAGMENT_SAMPLE = 256
_FRAGMENT_RUNS = 16
_FRAGMENT_BLOCK = 4096
_FRAGMENT_DISTINCT = 64
_ASCII_IDENTITY: dict[int, int | str] = {point: point for point in range(128)}
_ASCII_IDENTITY.update({ord(char): replacement for char, replacement in _CONTROL.items()})
_ASCII_IDENTITY[127] = r"\u007f"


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
        for char, unit, replacement in _SHORT_UNITS:
            if char in run:
                escaped = escaped.replace(unit, replacement)
        return escaped

    return _ESCAPE_ASCII_RUN.sub(escape_run, text)


def _fragmented(text: str) -> bool:
    """Sample the prefix: repeated short escape runs favor translation."""
    sample = text[:_FRAGMENT_SAMPLE]
    runs = list(islice(_ESCAPE_ASCII_RUN.finditer(sample), _FRAGMENT_RUNS))
    return len(runs) == _FRAGMENT_RUNS and len(set(sample)) <= _FRAGMENT_DISTINCT


class _TooDiverse(Exception):
    """Abort a bounded translation when a block has too many code points."""


class _AsciiTable(dict[int, int | str]):
    def __missing__(self, point: int) -> str:
        if len(self) >= 128 + _FRAGMENT_DISTINCT:
            raise _TooDiverse
        replacement = _escape_char(chr(point))
        self[point] = replacement
        return replacement


def _escape_ascii_fragmented(text: str) -> str:
    # Classify fixed-size blocks independently so an unusual prefix cannot
    # force the translation path (or an unbounded table) on diverse text.
    parts: list[str] = []
    for start in range(0, len(text), _FRAGMENT_BLOCK):
        block = text[start : start + _FRAGMENT_BLOCK]
        if block.isascii():
            parts.append(block.translate(_TRANSLATE_ASCII))
        elif _fragmented(block):
            try:
                parts.append(block.translate(_AsciiTable(_ASCII_IDENTITY)))
            except _TooDiverse:
                parts.append(_escape_ascii_runs(block))
        else:
            parts.append(_escape_ascii_runs(block))
    return "".join(parts)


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
        # Most object names and short string values need no escaping.
        if text.isascii() and text.isprintable() and '"' not in text and "\\" not in text:
            return f'"{text}"'
        pattern = _ESCAPE_ASCII if ensure_ascii else _ESCAPE_UNICODE
        return f'"{pattern.sub(_escape, text)}"'
    if text.isascii():
        table = _TRANSLATE_ASCII if ensure_ascii else _TRANSLATE_UNICODE
        return f'"{text.translate(table)}"'
    if ensure_ascii:
        if len(text) >= _FRAGMENT_MIN_LENGTH and _fragmented(text):
            return f'"{_escape_ascii_fragmented(text)}"'
        return f'"{_escape_ascii_runs(text)}"'
    return f'"{_escape_unicode(text)}"'
