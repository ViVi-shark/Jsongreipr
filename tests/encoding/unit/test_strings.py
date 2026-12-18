"""Verify the string-specific fast paths against the public escape rules."""

import json
import random
from io import StringIO

import jsongreipr as js
from jsongreipr._encoding.strings import quote


def _expected(text: str, ascii_only: bool) -> str:
    result = json.dumps(text, ensure_ascii=ascii_only)
    if not ascii_only:
        # The library also escapes raw surrogate code points in Unicode mode.
        result = "".join(
            f"\\u{ord(char):04x}" if 0xD800 <= ord(char) <= 0xDFFF else char for char in result
        )
    return result


def test_escape_paths_and_boundaries() -> None:
    controls = "".join(map(chr, range(32)))
    difficult = '"\\/\x7f\u00e9\u0301\ud800\udfff\U00010000\U0010ffff'
    cases = [
        "",
        "x" * 31,
        "x" * 32,
        "x" * 33,
        controls,
        (controls + difficult) * 5,
        "ASCII / " * 128,
        'a\n\\"' * 128,
        "雪😀\n" * 128,
        "日本語" * 128,
        "a" * 100 + "\u2603" + "b" * 100,
        "a" * 100 + "\u2603\n" + "b" * 100,
        "雪" * 32 + "\ud800" * 16,
        "a雪" * 128,
        "a".join(map(chr, range(128, 700))),
        r"\u000a\u005c\u0022" * 20 + difficult,
        "\u00e9" * 7 + "a" + "\u00e9" * 8 + "b" * 32,
    ]
    rng = random.Random(731)
    alphabet = controls + difficult + "abc" + r"\u000a"
    for length in (1, 31, 32, 33, 100, 1024):
        for _ in range(8):
            cases.append("".join(chr(rng.randrange(0x110000)) for _ in range(length)))
            cases.append("".join(rng.choices(alphabet, k=length)))
    for ascii_only in (False, True):
        for text in cases:
            expected = _expected(text, ascii_only)
            assert quote(text, ensure_ascii=ascii_only) == expected
            expected.encode("utf-8")
            document = {text: text}
            member = "{" + expected + ": " + expected + "}"
            encoder = js.JSONEncoder(ensure_ascii=ascii_only)
            stream = StringIO()
            js.dump(document, stream, ensure_ascii=ascii_only)
            assert js.dumps(document, ensure_ascii=ascii_only) == member
            assert stream.getvalue() == member
            assert encoder.encode(document) == member
            assert "".join(encoder.iterencode(document)) == member


def test_escape_subclass_uses_base_string_contents() -> None:
    class CustomString(str):
        def __str__(self) -> str:
            raise AssertionError("Custom __str__ must not be called")

        def __len__(self) -> int:
            raise AssertionError("Custom __len__ must not be called")

        def __getattribute__(self, name: str) -> object:
            raise AssertionError(name)

    for base in ("a\n", "a\n" * 64, "雪😀\n" * 64, "雪\ud800" * 64):
        text = CustomString(base)
        for ascii_only in (False, True):
            expected = _expected(base, ascii_only)
            assert quote(text, ensure_ascii=ascii_only) == expected
            assert js.dumps(text, ensure_ascii=ascii_only) == expected


def test_short_printable_ascii_and_adaptive_translation() -> None:
    cases = [chr(point) for point in range(128)]
    cases.extend("abc" + chr(point) + "xyz" for point in range(128))
    for size in (31, 32, 1023, 1024, 1025, 4095, 4096, 4097, 8192):
        cases.append(("a雪" * (size + 1))[:size])
        cases.append(("a😀\\\n\ud800" * (size + 1))[:size])
    # A fragmented prefix must not select an unbounded translation table.
    diverse = "".join(chr(0x10000 + point) for point in range(3840))
    cases.extend(
        (
            ("a雪" * 128 + diverse) * 3,
            "a雪" * 2047 + "\ud83d\ude00" + "a😀" * 2048,
            "a雪" * 128 + "x" * 8192,
            ("a雪" * 2048 + "😀" * 4096) * 2,
            "雪😀\n\t\\\"" * 1024,
        )
    )
    for text in cases:
        for ascii_only in (False, True):
            assert quote(text, ensure_ascii=ascii_only) == _expected(text, ascii_only)
