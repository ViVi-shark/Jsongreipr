"""Check bounded text aggregation without changing streaming or custom hooks."""

import json
from collections.abc import Iterator
from io import StringIO
from typing import cast

import jsongreipr as js


def test_aggregation_boundaries_and_streaming() -> None:
    for size in (0, 1, 511, 512, 513, 1023, 1024, 1025, 10_000):
        value = list(range(size))
        expected = json.dumps(value)
        encoder = js.JSONEncoder()
        assert js.dumps(value) == encoder.encode(value) == expected
        chunks = list(encoder.iterencode(value))
        assert "".join(chunks) == expected
        if size:
            assert chunks[:2] == ["[", "0"]
            assert len(chunks) == 2 * size + 1
        output = StringIO()
        js.dump(value, output)
        assert output.getvalue() == expected


def test_aggregation_mixed_unicode_and_defaults() -> None:
    class Custom:
        pass

    called: list[object] = []

    def default(obj: object) -> object:
        called.append(obj)
        return {"value": "雪😀", "array": [0, 1]}

    item = Custom()
    value: list[object] = [0] * 600 + [item, "a雪" * 2500, "\ud800", "end"]
    expected = json.dumps(value, default=lambda _: {"value": "雪😀", "array": [0, 1]})
    assert js.dumps(value, default=default) == expected
    assert called == [item]

    # Errors after the first batch must still propagate.
    try:
        js.dumps([0] * 600 + [float("nan")])
    except ValueError:
        pass
    else:
        raise AssertionError("Non-finite value must be rejected")
    try:
        js.dumps([0] * 600 + [{"1": 0, 1: 1}])
    except ValueError:
        pass
    else:
        raise AssertionError("Duplicate name must be rejected")


def test_custom_iterencode_keeps_original_join_behavior() -> None:
    class Custom(js.JSONEncoder):
        def iterencode(self, o: object) -> Iterator[str]:
            for _ in range(3000):
                yield "x"

    assert Custom().encode(None) == "x" * 3000

    consumed: list[bool] = []

    class Invalid(js.JSONEncoder):
        def iterencode(self, o: object) -> Iterator[str]:
            yield cast(str, 1)
            for _ in range(3000):
                yield "x"
            consumed.append(True)

    try:
        Invalid().encode(None)
    except TypeError:
        pass
    else:
        raise AssertionError("join must reject non-string chunks")
    assert consumed == [True]
