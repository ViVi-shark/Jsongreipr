"""Type-check client code without executing the example calls."""

from collections.abc import Iterator
from io import StringIO
from typing import Any, assert_type

import jsongreipr


class CustomEncoder(jsongreipr.JSONEncoder):
    def default(self, o: object) -> object:
        if isinstance(o, complex):
            return [o.real, o.imag]
        return super().default(o)


class TaggedEncoder(CustomEncoder):
    def __init__(self, *, tag: str, **options: Any) -> None:
        super().__init__(**options)
        self.tag = tag

    def default(self, o: object) -> object:
        if isinstance(o, complex):
            return {"tag": self.tag, "ascii": self.ensure_ascii, "number": super().default(o)}
        return super().default(o)


class TextWriter:
    def write(self, text: str, /) -> object:
        return len(text)


def check_api(value: object) -> None:
    encoder = CustomEncoder(allow_nan=False, allow_duplicate_keys=False)
    assert_type(encoder.encode(value), str)
    assert_type(encoder.iterencode(value), Iterator[str])
    assert_type(jsongreipr.dumps(value, cls=CustomEncoder, indent=2), str)
    assert_type(jsongreipr.dumps(value, separators=(",", ":"), default=str), str)
    jsongreipr.dump(value, StringIO(), skipkeys=True, sort_keys=True)
    assert_type(jsongreipr.dumps(value, cls=TaggedEncoder, tag="custom"), str)
    jsongreipr.dump(value, TextWriter(), cls=TaggedEncoder, tag="custom")
    assert_type(encoder.skipkeys, bool)
    assert_type(encoder.ensure_ascii, bool)
    assert_type(encoder.check_circular, bool)
    assert_type(encoder.allow_nan, bool)
    assert_type(encoder.sort_keys, bool)
    assert_type(encoder.allow_duplicate_keys, bool)
    assert_type(encoder.indent, int | str | None)
    assert_type(encoder.item_separator, str)
    assert_type(encoder.key_separator, str)
    assert_type(jsongreipr.JSONEncoder(default=str).default(value), object)
