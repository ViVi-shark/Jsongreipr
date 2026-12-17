"""Verify strict grammar, Unicode output, and duplicate rejection independently."""

import json
from io import StringIO
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import jsongreipr as js


def reject_constant(token: str) -> object:
    raise AssertionError(f"Non-standard constant: {token}")


def unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    seen: set[bytes] = set()
    for key, _ in pairs:
        token = key.encode("utf-16-le", errors="surrogatepass")
        assert token not in seen, "Repeated object name"
        seen.add(token)
    return dict(pairs)


def strict_load(text: str) -> object:
    assert not text.startswith("\ufeff")
    return json.loads(
        text.encode("utf-8"), parse_constant=reject_constant, object_pairs_hook=unique_object
    )


# Generate Unicode scalar values, including controls and supplementary characters.
leaf = (
    st.none()
    | st.booleans()
    | st.integers()
    | st.floats(allow_nan=False, allow_infinity=False)
    | st.text()
)
documents = st.recursive(
    leaf,
    lambda children: (
        st.lists(children, max_size=5)
        | st.dictionaries(st.text(max_size=12), children, max_size=5)
    ),
    max_leaves=30,
)


@settings(max_examples=400, deadline=None, derandomize=True)
@given(documents, st.booleans(), st.booleans(), st.sampled_from([None, 0, 2, "\t"]))
def test_strict_roundtrip(
    value: object, ascii_only: bool, sort_keys: bool, indent: int | str | None
) -> None:
    options: dict[str, Any] = {
        "ensure_ascii": ascii_only,
        "sort_keys": sort_keys,
        "indent": indent,
    }
    expected = json.dumps(value, allow_nan=False, **options)
    stream = StringIO()
    js.dump(value, stream, **options)
    encoder = js.JSONEncoder(**options)
    for text in (
        js.dumps(value, **options),
        stream.getvalue(),
        encoder.encode(value),
        "".join(encoder.iterencode(value)),
    ):
        assert text == expected
        assert strict_load(text) == value


@pytest.mark.parametrize("ascii_only", [True, False])
def test_every_unicode_codepoint(ascii_only: bool) -> None:
    for start in range(0, 0x110000, 4096):
        value = "".join(map(chr, range(start, min(start + 4096, 0x110000))))
        expected = json.dumps(value, ensure_ascii=ascii_only)
        if not ascii_only:
            expected = "".join(
                f"\\u{ord(c):04x}" if 0xD800 <= ord(c) <= 0xDFFF else c for c in expected
            )
        text = js.dumps(value, ensure_ascii=ascii_only)
        assert text == expected
        strict_load(text)


@settings(max_examples=150, deadline=None, derandomize=True)
@given(st.integers(), st.booleans())
def test_converted_key_collision(value: int, ascii_only: bool) -> None:
    data = {value: 1, str(value): 2}
    with pytest.raises(ValueError):
        js.dumps(data, ensure_ascii=ascii_only)
    text = js.dumps(data, ensure_ascii=ascii_only, allow_duplicate_keys=True)
    assert json.loads(text, object_pairs_hook=list) == [(str(value), 1), (str(value), 2)]
