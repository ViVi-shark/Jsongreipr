"""Exercise extension hooks, option forwarding, and isolated custom conversions."""

from collections.abc import Callable, Iterator
from io import StringIO
from typing import Any

import pytest

import jsongreipr as js

_ENTRIES = ("dump", "dumps", "encode", "iterencode")
_dump: Callable[..., object] = js.dump


class Box:
    def __init__(self, value: object) -> None:
        self.value = value


def _render(entry: str, value: object, **options: Any) -> str:
    if entry == "dump":
        stream = StringIO()
        assert _dump(value, stream, **options) is None
        assert not stream.closed
        return stream.getvalue()
    if entry == "dumps":
        return js.dumps(value, **options)
    cls = options.pop("cls", js.JSONEncoder)
    encoder: js.JSONEncoder = cls(**options)
    return encoder.encode(value) if entry == "encode" else "".join(encoder.iterencode(value))


@pytest.mark.parametrize("entry", ["dump", "dumps"])
@pytest.mark.parametrize("configured", [False, True])
def test_cls_receives_all_options_and_extra_keywords(entry: str, configured: bool) -> None:
    received: list[dict[str, object]] = []
    tags: list[str] = []

    class Encoder(js.JSONEncoder):
        def __init__(self, *, tag: str, **options: Any) -> None:
            super().__init__(**options)
            received.append(options.copy())
            tags.append(tag)

    defaults: dict[str, object] = {
        "skipkeys": False,
        "ensure_ascii": True,
        "check_circular": True,
        "allow_nan": False,
        "sort_keys": False,
        "indent": None,
        "separators": None,
        "default": None,
        "allow_duplicate_keys": False,
    }

    def callback(o: object) -> object:
        return "custom"

    custom = {
        "skipkeys": True,
        "ensure_ascii": False,
        "check_circular": False,
        "allow_nan": True,
        "sort_keys": True,
        "indent": "\t",
        "separators": (" , ", " : "),
        "default": callback,
        "allow_duplicate_keys": True,
    }
    options = custom if configured else {}
    assert _render(entry, 1, cls=Encoder, tag="example", **options) == "1"
    assert received == [custom if configured else defaults]
    assert tags == ["example"]


def test_cls_selects_the_public_method() -> None:
    events: list[str] = []

    class Encoder(js.JSONEncoder):
        def encode(self, o: object) -> str:
            events.append("encode")
            return '"encode"'

        def iterencode(self, o: object) -> Iterator[str]:
            events.append("iterencode")
            return iter(['"', "iterencode", '"'])

    assert js.dumps(object(), cls=Encoder) == '"encode"'
    assert events == ["encode"]
    output = StringIO()
    assert _dump(object(), output, cls=Encoder) is None
    assert output.getvalue() == '"iterencode"'
    assert events == ["encode", "iterencode"]


def test_base_encode_consumes_the_overridden_iterator() -> None:
    class Encoder(js.JSONEncoder):
        def iterencode(self, o: object) -> Iterator[str]:
            return iter(["[", "1", "]"])

    assert Encoder().encode(object()) == "[1]"
    assert js.dumps(object(), cls=Encoder) == "[1]"


@pytest.mark.parametrize("entry", ["dump", "dumps"])
def test_unknown_custom_keywords_are_not_silently_discarded(entry: str) -> None:
    class StrictEncoder(js.JSONEncoder):
        def __init__(self, *, tag: str, **options: Any) -> None:
            super().__init__(**options)
            self.tag = tag

    with pytest.raises(TypeError):
        _render(entry, 1, cls=StrictEncoder)
    with pytest.raises(TypeError):
        _render(entry, 1, cls=StrictEncoder, tag="ok", unexpected=True)


class BoxEncoder(js.JSONEncoder):
    def default(self, o: object) -> object:
        if isinstance(o, Box):
            return o.value
        return super().default(o)


@pytest.mark.parametrize("entry", _ENTRIES)
def test_default_chains_replacements_and_preserves_settings(entry: str) -> None:
    marker = Box("雪")
    data = Box({"z": Box([Box(marker), None]), "a": Box({"b": 2})})
    assert (
        _render(
            entry,
            data,
            cls=BoxEncoder,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        == '{"a":{"b":2},"z":["雪",null]}'
    )
    # The same custom object can appear in distinct branches.
    assert (
        _render(entry, [marker, marker], cls=BoxEncoder, ensure_ascii=False) == '["雪", "雪"]'
    )
    # Callback strings are data, not pre-encoded JSON fragments.
    assert _render(entry, Box('{"raw": true}'), cls=BoxEncoder) == r'"{\"raw\": true}"'


@pytest.mark.parametrize("entry", _ENTRIES)
def test_default_is_not_called_for_supported_values_or_keys(entry: str) -> None:
    calls: list[object] = []
    marker = Box(1)

    def callback(o: object) -> object:
        calls.append(o)
        return "converted"

    data = {("unsupported",): Box(2), "supported": [None, 3, 1.5, True, "str"], 1: marker}
    assert _render(entry, data, skipkeys=True, default=callback) == (
        '{"supported": [null, 3, 1.5, true, "str"], "1": "converted"}'
    )
    assert calls == [marker]
    calls.clear()
    with pytest.raises(TypeError):
        _render(entry, data, default=callback)
    assert calls == []


@pytest.mark.parametrize("entry", _ENTRIES)
def test_explicit_callback_replaces_the_subclass_hook(entry: str) -> None:
    class FalsyCallback:
        def __bool__(self) -> bool:
            return False

        def __call__(self, o: object) -> object:
            return "callback"

    callback = FalsyCallback()
    encoder = BoxEncoder(default=callback)
    assert encoder.default is callback
    assert encoder.default(Box(1)) == "callback"
    assert _render(entry, Box(1), cls=BoxEncoder, default=callback) == '"callback"'


@pytest.mark.parametrize("entry", _ENTRIES)
def test_replacement_cannot_bypass_strict_options(entry: str) -> None:
    with pytest.raises(ValueError, match="Non-finite"):
        _render(entry, Box({"n": float("inf")}), cls=BoxEncoder)
    assert (
        _render(entry, Box({"n": float("inf")}), cls=BoxEncoder, allow_nan=True)
        == '{"n": Infinity}'
    )

    replacement = Box({1: "a", "1": "b"})
    with pytest.raises(ValueError, match="Duplicate"):
        _render(entry, replacement, cls=BoxEncoder, allow_nan=True)
    assert (
        _render(entry, replacement, cls=BoxEncoder, allow_duplicate_keys=True)
        == '{"1": "a", "1": "b"}'
    )

    with pytest.raises(TypeError):
        _render(entry, Box({1: 1, "1": 2}), cls=BoxEncoder, sort_keys=True)
    with pytest.raises(TypeError):
        _render(entry, Box(object()), cls=BoxEncoder)


@pytest.mark.parametrize("entry", _ENTRIES)
@pytest.mark.parametrize("container", [False, True])
def test_callback_cycles_across_custom_objects(entry: str, container: bool) -> None:
    first = Box(None)
    second = Box([first] if container else first)
    first.value = second
    with pytest.raises(ValueError, match="Circular"):
        _render(entry, first, cls=BoxEncoder)


def test_disabled_circular_check_is_preserved_for_custom_replacements() -> None:
    marker = object()
    replacements = iter([marker, 1])

    def replace(value: object) -> object:
        assert value is marker
        return next(replacements)

    assert js.dumps(marker, check_circular=False, default=replace) == "1"


def test_reentrant_default_uses_an_independent_session() -> None:
    class ReentrantEncoder(js.JSONEncoder):
        def default(self, o: object) -> object:
            if isinstance(o, Box):
                return self.encode(o.value)
            return super().default(o)

    encoder = ReentrantEncoder(ensure_ascii=False)
    marker = Box("雪")
    assert encoder.encode([marker, marker]) == r'["\"雪\"", "\"雪\""]'


def test_failed_and_paused_custom_sessions_are_independent() -> None:
    marker = Box({"x": Box(1)})
    encoder = BoxEncoder()
    paused = encoder.iterencode(marker)
    assert next(paused) == "{"
    failure = Box(None)
    failure.value = [failure]
    with pytest.raises(ValueError, match="Circular"):
        encoder.encode(failure)
    assert encoder.encode(marker) == '{"x": 1}'
    assert "".join(paused) == '"x": 1}'
    assert encoder.encode(marker) == '{"x": 1}'


def test_writer_contract_for_custom_chunks() -> None:
    class Encoder(js.JSONEncoder):
        def iterencode(self, o: object) -> Iterator[str]:
            yield '"'
            yield "text"
            yield '"'

    class Writer:
        def __init__(self) -> None:
            self.chunks: list[str] = []

        def write(self, text: str, /) -> object:
            self.chunks.append(text)
            return object()

    writer = Writer()
    assert _dump(object(), writer, cls=Encoder) is None
    assert writer.chunks == ['"', "text", '"']


def test_writer_failure_closes_custom_iterator_without_reading_ahead() -> None:
    events: list[str] = []
    failure = OSError("write failed")

    class Encoder(js.JSONEncoder):
        def iterencode(self, o: object) -> Iterator[str]:
            try:
                events.append("first")
                yield "["
                events.append("next")
                yield "]"
            finally:
                events.append("close")

    class Writer:
        def write(self, text: str, /) -> None:
            raise failure

    with pytest.raises(OSError) as caught:
        js.dump(0, Writer(), cls=Encoder)
    assert caught.value is failure
    assert events == ["first", "close"]
