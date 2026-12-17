"""Compare the documented public call shapes without encoding any input."""

import inspect
import json
from collections.abc import Callable
from typing import get_type_hints

import pytest

import jsongreipr
from jsongreipr import JSONEncoder


@pytest.mark.parametrize(
    ("entry", "reference"),
    [
        (jsongreipr.dump, json.dump),
        (jsongreipr.dumps, json.dumps),
        (JSONEncoder, json.JSONEncoder),
    ],
    ids=["dump", "dumps", "JSONEncoder"],
)
def test_public_options(entry: Callable[..., object], reference: Callable[..., object]) -> None:
    actual = inspect.signature(entry).parameters
    standard = inspect.signature(reference).parameters
    shared = [name for name in actual if name != "allow_duplicate_keys"]
    assert shared == list(standard)
    for name, param in standard.items():
        expected = False if name == "allow_nan" else param.default
        assert actual[name].kind == param.kind
        assert actual[name].default is expected

    duplicate = actual["allow_duplicate_keys"]
    assert duplicate.kind == inspect.Parameter.KEYWORD_ONLY
    assert duplicate.default is False
    assert list(actual)[-1 if entry is JSONEncoder else -2] == "allow_duplicate_keys"


@pytest.mark.parametrize("method", ["encode", "iterencode", "default"])
def test_encoder_methods(method: str) -> None:
    params = inspect.signature(getattr(JSONEncoder, method)).parameters
    assert list(params) == ["self", "o"]
    assert params["o"].kind == inspect.Parameter.POSITIONAL_OR_KEYWORD
    assert params["o"].default is inspect.Parameter.empty


@pytest.mark.parametrize(
    "entry",
    [
        jsongreipr.dump,
        jsongreipr.dumps,
        JSONEncoder.__init__,
        JSONEncoder.encode,
        JSONEncoder.iterencode,
        JSONEncoder.default,
    ],
)
def test_annotations_resolve(entry: Callable[..., object]) -> None:
    expected = set(inspect.signature(entry).parameters) - {"self"}
    assert set(get_type_hints(entry)) == expected | {"return"}
