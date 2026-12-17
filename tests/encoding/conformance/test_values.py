"""Exercise the Phase 1 fixtures through each public output path."""

from collections.abc import Callable
from io import StringIO
from typing import Any

import pytest

import jsongreipr as js

Serializer = Callable[..., str]


def _stream(value: object, **options: Any) -> str:
    output = StringIO()
    js.dump(value, output, **options)
    return output.getvalue()


def _encode(value: object, **options: Any) -> str:
    return js.JSONEncoder(**options).encode(value)


def _chunks(value: object, **options: Any) -> str:
    return "".join(js.JSONEncoder(**options).iterencode(value))


@pytest.fixture(
    params=[js.dumps, _stream, _encode, _chunks], ids=["dumps", "dump", "encode", "iterencode"]
)
def serialize(request: pytest.FixtureRequest) -> Serializer:
    method: Serializer = request.param
    return method


@pytest.mark.parametrize(
    ("value", "options", "expected"),
    [
        pytest.param(None, {}, "null", id="T01"),
        pytest.param((True, False, None, [], {}), {}, "[true, false, null, [], {}]", id="T02"),
        pytest.param([2**53 + 1, -0.0, 1e-9], {}, "[9007199254740993, -0.0, 1e-09]", id="T03"),
        pytest.param({"日": "😀"}, {}, r'{"\u65e5": "\ud83d\ude00"}', id="T04"),
        pytest.param({"日": "😀"}, {"ensure_ascii": False}, '{"日": "😀"}', id="T05"),
        pytest.param('"\n\\\x00\x1f/\x7f', {}, r'"\"\n\\\u0000\u001f/\u007f"', id="T06"),
        pytest.param("\ud800", {"ensure_ascii": False}, r'"\ud800"', id="T07"),
        pytest.param([float("nan")], {}, ValueError, id="T08"),
        pytest.param({float("inf"): 1}, {"skipkeys": True}, ValueError, id="T09"),
        pytest.param(
            [float("nan"), float("inf"), -float("inf")],
            {"allow_nan": True},
            "[NaN, Infinity, -Infinity]",
            id="T10",
        ),
        pytest.param(
            {None: 1, False: 2, -0.5: 3}, {}, '{"null": 1, "false": 2, "-0.5": 3}', id="T11"
        ),
        pytest.param({(0,): object(), "a": 1}, {"skipkeys": True}, '{"a": 1}', id="T12"),
        pytest.param({(0,): 1}, {"skipkeys": True, "indent": 2}, "{}", id="T13"),
        pytest.param({10: 1, 2: 4}, {"sort_keys": True}, '{"2": 4, "10": 1}', id="T14"),
        pytest.param(
            {(0,): 1, "a": 2}, {"skipkeys": True, "sort_keys": True}, TypeError, id="T15"
        ),
        pytest.param({1: "a", "1": "b"}, {}, ValueError, id="T16"),
        pytest.param(
            {1: "a", "1": "b"}, {"allow_duplicate_keys": False}, ValueError, id="T16-explicit"
        ),
        pytest.param(
            {"b": [1, 2], "a": 3}, {"separators": (",", ":")}, '{"b":[1,2],"a":3}', id="T17"
        ),
        pytest.param(1, {"indent": "--"}, ValueError, id="T18"),
        pytest.param([1, 2], {"separators": ("/", ":")}, ValueError, id="T19"),
        pytest.param(object(), {"default": lambda o: "null"}, '"null"', id="T20"),
        pytest.param(object(), {"default": lambda o: float("-inf")}, ValueError, id="T21"),
        pytest.param(object(), {"default": lambda o: o}, ValueError, id="T22"),
        pytest.param({(0,): 1}, {"default": str}, TypeError, id="T23"),
        pytest.param(b"data", {}, TypeError, id="T24"),
        pytest.param(
            {"a": [1, 2], "b": {}},
            {"indent": 2},
            '{\n  "a": [\n    1,\n    2\n  ],\n  "b": {}\n}',
            id="T25",
        ),
        pytest.param(
            {1: "a", "1": "b"}, {"allow_duplicate_keys": True}, '{"1": "a", "1": "b"}', id="T33"
        ),
        pytest.param({"x": {None: 1, "null": 2}}, {"skipkeys": True}, ValueError, id="T34"),
        pytest.param({"x": [{"x": 1}, {"x": 2}]}, {}, '{"x": [{"x": 1}, {"x": 2}]}', id="T35"),
        pytest.param(
            object(), {"default": lambda o: {True: 1, "true": 2}}, ValueError, id="T36"
        ),
        pytest.param({1: "a", "1": "b"}, {"sort_keys": True}, TypeError, id="T37"),
        pytest.param(
            {float("inf"): 1, "Infinity": 2}, {"allow_nan": True}, ValueError, id="T38"
        ),
        pytest.param(
            {"😀": 1, "\ud83d\ude00": 2}, {"ensure_ascii": False}, ValueError, id="T39"
        ),
        pytest.param({"😀": 1, "\ud83d\ude00": 2}, {}, ValueError, id="T39-ascii"),
        pytest.param({"é": 1, "e\u0301": 2}, {}, r'{"\u00e9": 1, "e\u0301": 2}', id="T40"),
    ],
)
def test_documented_values(
    serialize: Serializer,
    value: object,
    options: dict[str, Any],
    expected: str | type[Exception],
) -> None:
    if isinstance(expected, str):
        text = serialize(value, **options)
        assert text == expected
        assert not text.encode("utf-8").startswith(b"\xef\xbb\xbf")
    else:
        with pytest.raises(expected):
            serialize(value, **options)


@pytest.mark.parametrize("number", [float("nan"), float("inf"), -float("inf")])
@pytest.mark.parametrize("position", ["root", "array", "key", "default"])
def test_t32_nonfinite_numbers(serialize: Serializer, number: float, position: str) -> None:
    values = {"root": number, "array": [number], "key": {number: 0}, "default": object()}
    with pytest.raises(ValueError):
        serialize(values[position], default=lambda o: number)
