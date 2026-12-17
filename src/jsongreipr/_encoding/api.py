"""File and string serialization entry points."""

from __future__ import annotations

from typing import Protocol

from .encoder import JSONEncoder, _Default


class _TextWriter(Protocol):
    def write(self, text: str, /) -> object: ...


def dump(
    obj: object,
    fp: _TextWriter,
    *,
    skipkeys: bool = False,
    ensure_ascii: bool = True,
    check_circular: bool = True,
    allow_nan: bool = False,
    cls: type[JSONEncoder] | None = None,
    indent: int | str | None = None,
    separators: tuple[str, str] | None = None,
    default: _Default | None = None,
    sort_keys: bool = False,
    allow_duplicate_keys: bool = False,
    **kw: object,
) -> None:
    """Write one JSON document to a text writer."""
    encoder = (JSONEncoder if cls is None else cls)(
        skipkeys=skipkeys,
        ensure_ascii=ensure_ascii,
        check_circular=check_circular,
        allow_nan=allow_nan,
        indent=indent,
        separators=separators,
        default=default,
        sort_keys=sort_keys,
        allow_duplicate_keys=allow_duplicate_keys,
        **kw,
    )
    chunks = encoder.iterencode(obj)
    try:
        for chunk in chunks:
            fp.write(chunk)
    except BaseException as error:
        # Release paused generator frames without closing the caller's stream.
        try:
            close = getattr(chunks, "close", None)
            if close is not None:
                close()
        except BaseException as cleanup_error:
            raise error from cleanup_error
        raise


def dumps(
    obj: object,
    *,
    skipkeys: bool = False,
    ensure_ascii: bool = True,
    check_circular: bool = True,
    allow_nan: bool = False,
    cls: type[JSONEncoder] | None = None,
    indent: int | str | None = None,
    separators: tuple[str, str] | None = None,
    default: _Default | None = None,
    sort_keys: bool = False,
    allow_duplicate_keys: bool = False,
    **kw: object,
) -> str:
    """Return one JSON document as text."""
    encoder = (JSONEncoder if cls is None else cls)(
        skipkeys=skipkeys,
        ensure_ascii=ensure_ascii,
        check_circular=check_circular,
        allow_nan=allow_nan,
        indent=indent,
        separators=separators,
        default=default,
        sort_keys=sort_keys,
        allow_duplicate_keys=allow_duplicate_keys,
        **kw,
    )
    return encoder.encode(obj)
