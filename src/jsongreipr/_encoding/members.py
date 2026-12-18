"""Select and validate object members before their values are visited."""

import re
from collections.abc import Generator, Mapping
from operator import itemgetter

from .options import Options
from .scalars import literal_token

_SURROGATE_PAIR = re.compile(r"[\ud800-\udbff][\udc00-\udfff]")


def key_name(key: object, options: Options) -> str | None:
    """Return an unquoted name, reserving None for skipped keys."""
    if isinstance(key, str):
        return str.__str__(key)
    name = literal_token(key, allow_nan=options.allow_nan)
    if name is None and not options.skipkeys:
        raise TypeError(f"Unsupported JSON object key type: {type(key).__name__}")
    return name


def name_token(name: str) -> str:
    """Canonicalize paired surrogates, preserving UTF-16 code-unit equality."""
    if name.isascii() or not _SURROGATE_PAIR.search(name):
        return name
    return name.encode("utf-16-le", errors="surrogatepass").decode(
        "utf-16-le", errors="surrogatepass"
    )


def iter_members(
    mapping: Mapping[object, object], options: Options
) -> Generator[tuple[str, object], None, None]:
    """Keep duplicate detection local to this object and preserve member order."""
    items = mapping.items()
    ordered = sorted(items, key=itemgetter(0)) if options.sort_keys else items
    # A compact string-keyed dictionary stores only the canonical name and
    # a shared None value; no encoded byte names or hash-only comparisons.
    seen: dict[str, None] | None = None if options.allow_duplicate_keys else {}
    try:
        for key, value in ordered:
            name = key if type(key) is str else key_name(key, options)
            if name is None:
                continue
            if seen is not None:
                token = name if name.isascii() else name_token(name)
                if token in seen:
                    raise ValueError(f"Duplicate JSON object name: {name!r}")
                seen[token] = None
            yield name, value
    finally:
        if seen is not None:
            seen.clear()
        del ordered
