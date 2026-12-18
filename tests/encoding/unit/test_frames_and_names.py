"""Exercise the single traversal loop and compact exact name index."""

import json
from collections.abc import Generator, Iterator
from io import StringIO

import jsongreipr as js
from jsongreipr._encoding.members import name_token


def test_resume_custom_array_iterator_without_reading_ahead() -> None:
    events: list[str] = []

    class Cursor:
        def __init__(self) -> None:
            self.values: Iterator[object] = iter([1, [2], 3])

        def __iter__(self) -> Iterator[object]:
            events.append("cursor-iter")
            return self

        def __next__(self) -> object:
            events.append("next")
            return next(self.values)

    class Array(list[object]):
        def __iter__(self) -> Iterator[object]:
            events.append("array-iter")
            return Cursor()

    encoder = js.JSONEncoder()
    chunks = encoder.iterencode(Array())
    assert next(chunks) == "["
    assert not events
    assert next(chunks) == "1"
    assert events == ["array-iter", "next"]
    assert next(chunks) == ", "
    assert next(chunks) == "["
    assert events == ["array-iter", "next", "next"]
    assert list(chunks) == ["2", "]", ", ", "3", "]"]
    assert events == ["array-iter", "next", "next", "next", "next"]

    events.clear()
    paused = encoder.iterencode(Array())
    assert next(paused) == "["
    assert isinstance(paused, Generator)
    paused.close()
    assert not events


def test_name_tokens_reuse_strings_and_preserve_utf16_equivalence() -> None:
    names = ["", "ascii", "雪", "😀", "\ud83d", "\ude00", "e\u0301", "é"]
    for name in names:
        assert name_token(name) is name
    names.extend(["\ud83d\ude00", "\ud800\ud800\udfff", "\U000103ff\udfff"])
    for left in names:
        for right in names:
            assert (name_token(left) == name_token(right)) == (
                left.encode("utf-16-le", "surrogatepass")
                == right.encode("utf-16-le", "surrogatepass")
            )


def test_wide_name_index_detects_late_duplicate_without_output() -> None:
    marker = object()
    for first, second in (("1", 1), ("😀", "\ud83d\ude00")):
        for ascii_only in (True, False):
            mapping: dict[object, object] = {first: 0}
            mapping.update({f"k{i:08d}": i for i in range(5000)})
            prefix = js.dumps(mapping, ensure_ascii=ascii_only)[:-1]
            mapping[second] = marker
            called: list[object] = []
            output = StringIO()
            try:
                js.dump(mapping, output, ensure_ascii=ascii_only, default=called.append)
            except ValueError as error:
                assert "Duplicate" in str(error)
                assert output.getvalue() == prefix
                assert not called
            else:
                raise AssertionError("Duplicate name must be rejected")
            result = js.dumps(
                mapping, ensure_ascii=ascii_only, default=lambda _: 1, allow_duplicate_keys=True
            )
            pairs = json.loads(result, object_pairs_hook=list)
            assert pairs[0][0] == pairs[-1][0]
            assert pairs[-1][1] == 1


def test_custom_names_and_mapping_length_are_not_used_for_identity() -> None:
    class Name(str):
        def __hash__(self) -> int:
            return hash("name") ^ 1

        def __eq__(self, other: object) -> bool:
            return self is other

    class Mapping(dict[object, object]):
        def __len__(self) -> int:
            raise AssertionError("User length method must not be called")

    mapping = Mapping({"name": 0, Name("name"): 1})
    output = StringIO()
    try:
        js.dump(mapping, output)
    except ValueError as error:
        assert "Duplicate" in str(error)
        assert output.getvalue() == '{"name": 0'
    else:
        raise AssertionError("Duplicate name must be rejected")
