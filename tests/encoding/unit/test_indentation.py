"""Exercise deferred indentation and bounded retention on suspended frames."""

import json
import tracemalloc
from collections.abc import Iterator
from io import StringIO

import pytest

import jsongreipr as js


@pytest.mark.parametrize("unit", [" " * 128, "\t \r\n" * 37, "\t" * 1025])
def test_indented_lines_match_stream_and_standard(unit: str) -> None:
    # Cross the inline threshold, then revisit parents after nested children.
    value: object = ["雪😀", {}, [], "x" * 2000]
    for _ in range(9):
        value = {"a": 1, "b": [0, value, 2], "c": False}
    separators = ("\n ,\t", "\r: ")
    expected = json.dumps(value, indent=unit, separators=separators, ensure_ascii=False)
    encoder = js.JSONEncoder(indent=unit, separators=separators, ensure_ascii=False)
    assert encoder.encode(value) == expected
    assert "".join(encoder.iterencode(value)) == expected
    stream = StringIO()
    js.dump(value, stream, indent=unit, separators=separators, ensure_ascii=False)
    assert stream.getvalue() == expected


def test_indented_batch_boundaries() -> None:
    # Exactly 1024 fragments before the end or the first deferred line.
    items: list[object] = [[]] + [0] * 509
    for value in (items, [*items, [1]], [[1], *items, 2, 3], [[1], *items[:-1]]):
        assert js.dumps(value, indent=1024) == json.dumps(value, indent=1024)


def test_deferred_lines_preserve_hooks_and_errors() -> None:
    class Custom(js.JSONEncoder):
        def iterencode(self, o: object) -> Iterator[str]:
            yield "custom"

    assert Custom(indent=2048).encode(None) == "custom"
    calls: list[object] = []
    marker = object()
    encoder = js.JSONEncoder(indent=2048, default=calls.append)
    with pytest.raises(ValueError, match="Duplicate"):
        encoder.encode([marker, {1: True, "1": marker}])
    assert calls == [marker]
    assert encoder.encode([marker]) == "[\n" + " " * 2048 + "null\n]"
    assert calls == [marker, marker]


@pytest.mark.skipif(tracemalloc.is_tracing(), reason="Respect an existing tracing session")
def test_deep_indentation_memory() -> None:
    # Scale up the indent unit to expose quadratic retention with a modest document.
    value: object = {"type": "text", "text": "x"}
    for _ in range(300):
        value = {"type": "block_quote", "contents": [value]}
    encoder = js.JSONEncoder(indent=32, ensure_ascii=False)
    tracemalloc.start()
    try:
        length = sum(map(len, encoder.iterencode(value)))
        _, stream_peak = tracemalloc.get_traced_memory()
        tracemalloc.reset_peak()
        result = encoder.encode(value)
        _, encode_peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert len(result) == length
    # ASCII output alone takes ~14 MiB. Allow generous room for interpreter differences.
    assert stream_peak < length // 8
    assert encode_peak < length * 3 // 2
