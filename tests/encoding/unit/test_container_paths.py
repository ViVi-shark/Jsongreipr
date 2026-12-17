"""Verify direct scalar traversal and the ASCII member-token fast path."""

import json
from collections.abc import Generator
from io import StringIO
from typing import Any

import jsongreipr as js
from jsongreipr._encoding.members import name_token


def test_flat_and_mixed_containers() -> None:
    values: list[object] = [None, True, False, 1, -42, 1.25, "ascii", "雪", [], {"x": 1}]
    documents: list[object] = [
        list(range(10_000)),
        tuple(range(10_000)),
        {f"k{i:08d}": i for i in reversed(range(10_000))},
        values,
        dict(zip(map(str, range(len(values))), values, strict=True)),
    ]
    for value in documents:
        for indent in (None, 0, 2, "\t"):
            for sort_keys in (False, True):
                options: dict[str, Any] = {
                    "indent": indent,
                    "sort_keys": sort_keys,
                    "separators": (" , ", " : "),
                    "allow_nan": False,
                }
                expected = json.dumps(value, **options)
                for allow_duplicates in (False, True):
                    encoder = js.JSONEncoder(allow_duplicate_keys=allow_duplicates, **options)
                    output = StringIO()
                    js.dump(value, output, allow_duplicate_keys=allow_duplicates, **options)
                    assert output.getvalue() == expected
                    text = js.dumps(value, allow_duplicate_keys=allow_duplicates, **options)
                    assert text == expected
                    assert encoder.encode(value) == expected
                    assert "".join(encoder.iterencode(value)) == expected


def test_scalar_subclasses_and_failure_order() -> None:
    class Number(int):
        def __str__(self) -> str:
            return "invalid"

        def __repr__(self) -> str:
            return "invalid"

    assert js.dumps([Number(4), True]) == "[4, true]"
    assert js.dumps({"x": Number(4), "y": True}) == '{"x": 4, "y": true}'
    for value, prefix in (
        ([1, float("nan")], "[1, "),
        ({"x": 1, "y": float("nan")}, '{"x": 1, "y": '),
    ):
        output = StringIO()
        try:
            js.dump(value, output)
        except ValueError:
            assert output.getvalue() == prefix
        else:
            raise AssertionError("Non-finite number must be rejected")


def test_ascii_and_utf16_tokens_share_exact_name_equality() -> None:
    name = "key00001"
    assert name_token(name) is name
    assert name_token("😀") == name_token("\ud83d\ude00")
    assert name_token("a") != name_token("á")
    assert name_token(r"\u0061") != name_token("a")
    for value, expected_prefix in (
        ({"1": 0, 1: 1}, '{"1": 0'),
        ({"😀": 0, "\ud83d\ude00": 1}, r'{"\ud83d\ude00": 0'),
        ({"true": 0, True: 1}, '{"true": 0'),
        ({"null": 0, None: 1}, '{"null": 0'),
    ):
        output = StringIO()
        try:
            js.dump(value, output)
        except ValueError:
            assert output.getvalue() == expected_prefix
        else:
            raise AssertionError("Duplicate must be rejected")
        assert len(list(js.JSONEncoder(allow_duplicate_keys=True).iterencode(value))) > 0


def test_deep_traversal_and_early_close() -> None:
    value: object = 1
    for _ in range(4000):
        value = [{"x": value}]
    encoder = js.JSONEncoder()
    expected = '[{"x": ' * 4000 + "1" + "}]" * 4000
    assert encoder.encode(value) == expected
    chunks = encoder.iterencode(value)
    assert next(chunks) == "["
    assert next(chunks) == "{"
    assert isinstance(chunks, Generator)
    chunks.close()
    assert encoder.encode(value) == expected
