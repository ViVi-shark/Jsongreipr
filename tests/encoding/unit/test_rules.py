"""Exercise individual encoding rules and their interactions."""

import json
from io import StringIO
from typing import Any

import pytest

import jsongreipr as js
from jsongreipr._encoding import members
from jsongreipr._encoding.strings import quote


@pytest.mark.parametrize("ascii_only", [False, True])
def test_control_and_unicode_boundaries(ascii_only: bool) -> None:
    text = "".join(chr(i) for i in range(32)) + '"\\/\x7f\ud7ff\ue000\uffff\U00010000\U0010ffff'
    rendered = quote(text, ensure_ascii=ascii_only)
    assert rendered == json.dumps(text, ensure_ascii=ascii_only)
    assert json.loads(rendered.encode("utf-8")) == text
    assert quote("\ud800\udfff", ensure_ascii=ascii_only) == r'"\ud800\udfff"'
    assert js.dumps({"\ud800": "\udfff"}, ensure_ascii=ascii_only) == r'{"\ud800": "\udfff"}'


def test_base_type_contents_win_over_custom_display() -> None:
    class Number(int):
        def __repr__(self) -> str:
            return "invalid"

    class Fraction(float):
        def __float__(self) -> float:
            raise AssertionError

        def __repr__(self) -> str:
            return "invalid"

    class Name(str):
        def __str__(self) -> str:
            return "invalid"

    assert js.dumps({Name("key"): [Number(4), Fraction(0.25), Name("a")]}) == (
        '{"key": [4, 0.25, "a"]}'
    )


@pytest.mark.parametrize(
    ("options", "error"),
    [
        ({"indent": 0.5}, TypeError),
        ({"indent": "\v"}, ValueError),
        ({"indent": "\u3000"}, ValueError),
        ({"separators": [",", ":"]}, TypeError),
        ({"separators": (",",)}, ValueError),
        ({"separators": (",", 0)}, TypeError),
        ({"separators": (",,", ":")}, ValueError),
        ({"separators": (",", ":\v")}, ValueError),
    ],
)
def test_invalid_layout_before_write(options: dict[str, Any], error: type[Exception]) -> None:
    output = StringIO()
    with pytest.raises(error):
        js.dump(1, output, **options)
    assert output.getvalue() == ""


def test_skip_unaccepted_keys_without_separators() -> None:
    data = {(0,): object(), "": 1, (1,): object(), "b": 2, (2,): object()}
    assert js.dumps(data, skipkeys=True, indent=0) == '{\n"": 1,\n"b": 2\n}'
    child = {"y": 1, "x": 2}
    nested = {"z": child, "a": 3}
    assert js.dumps(nested, sort_keys=True) == '{"a": 3, "z": {"x": 2, "y": 1}}'
    assert list(nested) == ["z", "a"]
    assert list(child) == ["y", "x"]


def test_duplicate_check_is_optional_and_independent(monkeypatch: pytest.MonkeyPatch) -> None:
    values = {float("inf"): 1, "Infinity": 2}
    with pytest.raises(ValueError, match="Non-finite"):
        js.dumps(values)
    with pytest.raises(ValueError, match="Duplicate"):
        js.dumps(values, allow_nan=True, check_circular=False)

    def unexpected(name: str) -> bytes:
        raise AssertionError("Duplicate comparison should have been disabled")

    monkeypatch.setattr(members, "name_token", unexpected)
    with pytest.raises(ValueError, match="Non-finite"):
        js.dumps(values, allow_duplicate_keys=True)
    text = js.dumps(values, allow_nan=True, allow_duplicate_keys=True)
    assert json.loads(text, object_pairs_hook=list) == [("Infinity", 1), ("Infinity", 2)]


def test_literal_escape_sequence_is_distinct_from_its_decoded_form() -> None:
    values = {"a": 1, r"\u0061": 2, "A": 3}
    assert json.loads(js.dumps(values)) == values
