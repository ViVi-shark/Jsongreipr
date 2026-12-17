"""Compare the common JSON subset against the standard library."""

import json

from hypothesis import given, settings
from hypothesis import strategies as st

import jsongreipr as js

_scalars = (
    st.none()
    | st.booleans()
    | st.integers(min_value=-(10**100), max_value=10**100)
    | st.floats(allow_nan=False, allow_infinity=False)
    | st.text(max_size=36)
)
_documents = st.recursive(
    _scalars,
    lambda child: (
        st.lists(child, max_size=5) | st.dictionaries(st.text(max_size=16), child, max_size=5)
    ),
    max_leaves=25,
)


@settings(max_examples=250, deadline=None, derandomize=True)
@given(
    value=_documents,
    ascii_only=st.booleans(),
    ordered=st.booleans(),
    indent=st.sampled_from([None, -1, 0, 2, "", "\t"]),
    separators=st.sampled_from([None, (",", ":"), (" , ", "\t: ")]),
)
def test_rendering(
    value: object,
    ascii_only: bool,
    ordered: bool,
    indent: int | str | None,
    separators: tuple[str, str] | None,
) -> None:
    expected = json.dumps(
        value,
        ensure_ascii=ascii_only,
        sort_keys=ordered,
        indent=indent,
        separators=separators,
        allow_nan=False,
    )
    result = js.dumps(
        value, ensure_ascii=ascii_only, sort_keys=ordered, indent=indent, separators=separators
    )
    assert result == expected
    assert json.loads(result) == value
    if ascii_only:
        assert result.isascii()
