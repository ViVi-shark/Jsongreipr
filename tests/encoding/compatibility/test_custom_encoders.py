"""Compare standard-style custom encoders and read-only configuration views."""

import json
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from io import StringIO
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import jsongreipr as js


@dataclass(frozen=True)
class Record:
    name: str
    value: object


def _adapt(o: object, ensure_ascii: bool) -> object:
    if isinstance(o, Record):
        return {"name": o.name, "value": o.value, "ascii": ensure_ascii}
    if isinstance(o, Decimal):
        return str(o)
    if isinstance(o, date):
        return o.isoformat()
    if isinstance(o, complex):
        return [o.real, o.imag]
    raise TypeError("Unsupported input")


class CustomEncoder(js.JSONEncoder):
    def default(self, o: object) -> object:
        return _adapt(o, self.ensure_ascii)


class StandardEncoder(json.JSONEncoder):
    def default(self, o: object) -> object:
        return _adapt(o, self.ensure_ascii)


@pytest.mark.parametrize("ensure_ascii", [False, True])
@pytest.mark.parametrize("indent", [None, -2, 0, 2, "\t"])
def test_custom_encoder_output(ensure_ascii: bool, indent: int | str | None) -> None:
    value = Record("雪", [Decimal("1.2300"), date(2026, 12, 17), 2 + 3j])
    options: dict[str, Any] = {
        "ensure_ascii": ensure_ascii,
        "indent": indent,
        "sort_keys": True,
        "allow_nan": False,
    }
    expected = json.dumps(value, cls=StandardEncoder, **options)
    assert js.dumps(value, cls=CustomEncoder, **options) == expected
    local, standard = StringIO(), StringIO()
    js.dump(value, local, cls=CustomEncoder, **options)
    json.dump(value, standard, cls=StandardEncoder, **options)
    assert local.getvalue() == standard.getvalue() == expected
    encoder = CustomEncoder(**options)
    assert encoder.encode(value) == "".join(encoder.iterencode(value)) == expected


@pytest.mark.parametrize("indent", [None, -2, 0, 2, "\t"])
@pytest.mark.parametrize("separators", [None, (",", ":"), (" , ", " : ")])
def test_configuration_views_match_standard(
    indent: int | str | None, separators: tuple[str, str] | None
) -> None:
    options: dict[str, Any] = {
        "skipkeys": True,
        "ensure_ascii": False,
        "check_circular": False,
        "allow_nan": False,
        "sort_keys": True,
        "indent": indent,
        "separators": separators,
    }
    encoder = js.JSONEncoder(**options)
    standard = json.JSONEncoder(**options)
    attributes = (
        "skipkeys",
        "ensure_ascii",
        "check_circular",
        "allow_nan",
        "sort_keys",
        "indent",
        "item_separator",
        "key_separator",
    )
    for attribute in attributes:
        assert getattr(encoder, attribute) == getattr(standard, attribute)
    for attribute in (*attributes, "allow_duplicate_keys"):
        with pytest.raises(AttributeError):
            setattr(encoder, attribute, True)
    assert not encoder.allow_duplicate_keys
    assert js.JSONEncoder(allow_duplicate_keys=True).allow_duplicate_keys


def test_direct_default_matches_standard_callback_binding() -> None:
    def callback(o: object) -> object:
        return "converted"

    for encoder in (CustomEncoder(default=callback), StandardEncoder(default=callback)):
        assert encoder.default is callback
        assert encoder.default(object()) == "converted"
        assert encoder.encode(object()) == '"converted"'
    with pytest.raises(TypeError):
        js.JSONEncoder().default(object())


@settings(max_examples=150, deadline=None, derandomize=True)
@given(
    name=st.text(max_size=20),
    number=st.integers(min_value=-(10**50), max_value=10**50),
    ensure_ascii=st.booleans(),
    indent=st.sampled_from([None, 0, 2, "\t"]),
)
def test_generated_custom_replacements(
    name: str, number: int, ensure_ascii: bool, indent: int | str | None
) -> None:
    obj = Record(name, Record("inner", Decimal(number)))
    actual = js.dumps(obj, cls=CustomEncoder, ensure_ascii=ensure_ascii, indent=indent)
    expected = json.dumps(
        obj, cls=StandardEncoder, ensure_ascii=ensure_ascii, indent=indent, allow_nan=False
    )
    assert actual == expected
