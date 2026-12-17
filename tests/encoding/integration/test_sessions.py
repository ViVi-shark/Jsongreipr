"""Check session isolation, error propagation, and writer ownership."""

import builtins
import sys
from collections.abc import Callable, Iterator
from contextlib import closing
from enum import Enum, IntEnum
from io import BytesIO, StringIO
from typing import Any, cast

import pytest

import jsongreipr as js


def test_t26_text_stream_and_chunks_agree() -> None:
    data = {"name": "雪", "active": True}
    encoder = js.JSONEncoder(ensure_ascii=False)
    expected = '{"name": "雪", "active": true}'
    assert encoder.encode(data) == expected
    assert "".join(encoder.iterencode(data)) == expected
    assert js.dumps(data, ensure_ascii=False) == expected
    output = StringIO()
    write: Callable[..., object] = js.dump
    assert write(data, output, ensure_ascii=False) is None
    assert not output.closed
    assert output.getvalue() == expected


def test_t27_subclass_and_explicit_callback() -> None:
    class Tagged(js.JSONEncoder):
        def __init__(self, *, tag: str, **options: Any) -> None:
            super().__init__(**options)
            self.tag = tag

        def default(self, o: object) -> object:
            return self.tag

    class Falsy:
        def __bool__(self) -> bool:
            return False

        def __call__(self, o: object) -> object:
            return 0

    marker = object()
    assert js.dumps(marker, cls=Tagged, tag="tag") == '"tag"'
    assert js.dumps(marker, cls=Tagged, tag="tag", default=Falsy()) == "0"
    output = StringIO()
    js.dump(marker, output, cls=Tagged, tag="tag")
    assert output.getvalue() == '"tag"'
    with pytest.raises(TypeError):
        js.dumps(marker, tag="unknown")


def test_t28_shared_values_cycles_and_reuse() -> None:
    encoder = js.JSONEncoder()
    child: list[object] = [1]
    assert encoder.encode([child, child]) == "[[1], [1]]"
    child.append(child)
    with pytest.raises(ValueError, match="Circular"):
        encoder.encode(child)
    child.pop()
    assert encoder.encode(child) == "[1]"
    child.append({"nested": (child,)})
    with pytest.raises(ValueError, match="Circular"):
        encoder.encode(child)
    with pytest.raises(ValueError, match="Circular"):
        js.dumps(object(), default=lambda obj: [obj])


def test_t29_write_failure_stops_traversal() -> None:
    events: list[str] = []
    failure = OSError("write failed")

    class Sink:
        def write(self, chunk: str) -> None:
            if events:
                raise failure
            events.append(chunk)

    with pytest.raises(OSError) as caught:
        js.dump([1, object()], Sink(), default=lambda o: events.append("visited"))
    assert caught.value is failure
    assert events == ["["]


def test_conversion_errors() -> None:
    error = LookupError("invalid conversion")

    def fail(o: object) -> object:
        raise error

    def stop(o: object) -> object:
        raise StopIteration

    with pytest.raises(LookupError) as caught:
        js.dumps(object(), default=fail)
    assert caught.value is error
    with pytest.raises(RuntimeError) as converted:
        js.dumps(object(), default=stop)
    assert isinstance(converted.value.__cause__, StopIteration)


def test_t30_enums_and_builtin_mappings() -> None:
    class Count(IntEnum):
        ONE = 1

    class Ratio(float, Enum):
        HALF = 0.5

    assert js.dumps({Count.ONE: Ratio.HALF}) == '{"1": 0.5}'
    assert js.dumps(Count.ONE) == "1"
    if hasattr(builtins, "frozendict"):
        assert js.dumps(builtins.frozendict(a=1)) == '{"a": 1}'


@pytest.mark.parametrize("check_circular", [True, False])
def test_t31_deep_nesting(check_circular: bool) -> None:
    limit = sys.getrecursionlimit()
    value: object = 0
    layers = limit // 3 + 1
    for _ in range(layers):
        value = [{"x": (value,)}]
    expected = '[{"x": [' * layers + "0" + "]}]" * layers

    encoder = js.JSONEncoder(check_circular=check_circular)
    assert encoder.encode(value) == expected
    assert "".join(encoder.iterencode(value)) == expected
    assert js.dumps(value, check_circular=check_circular) == expected
    output = StringIO()
    js.dump(value, output, check_circular=check_circular)
    assert output.getvalue() == expected
    assert sys.getrecursionlimit() == limit


def test_deep_default_chain_and_cycle() -> None:
    class Wrapped:
        def __init__(self, value: object) -> None:
            self.value = value

    def unwrap(value: object) -> object:
        assert isinstance(value, Wrapped)
        return value.value

    leaf = Wrapped(0)
    value = leaf
    for _ in range(sys.getrecursionlimit()):
        value = Wrapped(value)
    encoder = js.JSONEncoder(default=unwrap, indent=2)
    assert encoder.encode([value, value]) == "[\n  0,\n  0\n]"
    leaf.value = value
    with pytest.raises(ValueError, match="Circular"):
        encoder.encode(value)


def test_t31_integer_conversion_limit() -> None:
    digits = sys.get_int_max_str_digits()
    if 0 < digits <= 100_000:
        with pytest.raises(ValueError):
            js.dumps(10 ** (digits + 100))
    assert sys.get_int_max_str_digits() == digits


def test_t41_duplicate_fails_before_name_or_callback() -> None:
    calls: list[object] = []
    data = {1: "a", "1": object()}
    encoder = js.JSONEncoder(default=calls.append)
    chunks: list[str] = []
    with pytest.raises(ValueError, match="Duplicate"):
        chunks.extend(encoder.iterencode(data))
    assert "".join(chunks) == '{"1": "a"'
    assert encoder.encode({"1": "c"}) == '{"1": "c"}'
    stream = StringIO()
    with pytest.raises(ValueError, match="Duplicate"):
        js.dump(data, stream, default=calls.append)
    assert stream.getvalue() == '{"1": "a"'
    assert not calls


def test_independent_iterators_and_early_close() -> None:
    encoder = js.JSONEncoder()
    value = {"a": [1, 2]}
    left = encoder.iterencode(value)
    right = encoder.iterencode(value)
    with closing(cast(Any, left)):
        assert next(left) == next(right) == "{"
        assert next(left) == next(right) == '"a"'
    assert "".join(right) == ": [1, 2]}"
    assert encoder.encode(value) == '{"a": [1, 2]}'
    assert js.dumps(value, check_circular=False) == encoder.encode(value)


def test_writer_error_survives_cleanup_failure() -> None:
    class FailingClose(js.JSONEncoder):
        def iterencode(self, o: object) -> Iterator[str]:
            try:
                yield "1"
            finally:
                raise LookupError("cleanup failed")

    class PlainIterator(js.JSONEncoder):
        def iterencode(self, o: object) -> Iterator[str]:
            return iter(["1"])

    with pytest.raises(AttributeError):
        js.dump(1, cast(Any, object()), cls=PlainIterator)
    with pytest.raises(TypeError) as caught:
        js.dump(1, cast(Any, BytesIO()), cls=FailingClose)
    assert isinstance(caught.value.__cause__, LookupError)
