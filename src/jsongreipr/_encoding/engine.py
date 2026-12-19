"""Walk Python values and yield text fragments for one serialization."""

import builtins
from collections.abc import Callable, Generator, Iterator, Mapping
from dataclasses import dataclass
from typing import TypeGuard, overload

from .formatting import IndentedLine
from .members import iter_members
from .options import Options
from .scalars import literal_token
from .state import ActivePath
from .strings import quote

_Chunks = Generator[str | IndentedLine, None, None]
_MAX_CACHED_SEPARATOR = 1024
_Members = Generator[tuple[str, object], None, None]
_OBJECT_TYPES = (dict, getattr(builtins, "frozendict", dict))


def _cached_separator(separator: str | IndentedLine | None) -> str | IndentedLine | None:
    # A long separator per suspended parent would retain quadratic whitespace.
    if isinstance(separator, str) and len(separator) > _MAX_CACHED_SEPARATOR:
        return None
    return separator


def _is_object(value: object) -> TypeGuard[Mapping[object, object]]:
    return isinstance(value, _OBJECT_TYPES)


def _iter_custom_array(seq: list[object] | tuple[object, ...]) -> Iterator[object]:
    """Adapt a subclass iterator without calling its __iter__ again."""
    iterator = iter(seq)
    while True:
        try:
            item = next(iterator)
        except StopIteration:
            return
        yield item


@dataclass(slots=True)
class _ArrayFrame:
    owner: object
    depth: int
    separator: str | IndentedLine | None
    items: Iterator[object] | None = None
    first: bool = True


@dataclass(slots=True)
class _ObjectFrame:
    owner: object
    depth: int
    separator: str | IndentedLine | None
    items: _Members | None = None
    first: bool = True


@dataclass(slots=True)
class _FallbackFrame:
    owner: object


_Frame = _ArrayFrame | _ObjectFrame | _FallbackFrame


class Session:
    """Isolate traversal state even when two iterators share an encoder."""

    def __init__(self, options: Options, fallback: Callable[[object], object]) -> None:
        self._options = options
        self._fallback = fallback
        self._path = ActivePath(options.check_circular)

    def _release(self, frame: _Frame) -> None:
        try:
            if isinstance(frame, _ObjectFrame) and frame.items is not None:
                frame.items.close()
            if isinstance(frame, (_ArrayFrame, _ObjectFrame)):
                frame.items = None
        finally:
            self._path.leave(frame.owner)

    @overload
    def iter_value(self, o: object, depth: int) -> Generator[str, None, None]: ...

    @overload
    def iter_value(self, o: object, depth: int, *, defer_after: int) -> _Chunks: ...

    def iter_value(self, o: object, depth: int, *, defer_after: int | None = None) -> _Chunks:
        options = self._options
        layout = options.layout
        ensure_ascii, allow_nan = options.ensure_ascii, options.allow_nan
        initial_separator = layout.item_separator if layout.indent_unit is None else None
        stack: list[_Frame] = []
        try:
            while True:
                if type(o) is int:
                    yield str(o)
                elif isinstance(o, str):
                    yield quote(o, ensure_ascii=ensure_ascii)
                elif (token := literal_token(o, allow_nan=allow_nan)) is not None:
                    yield token
                elif isinstance(o, (list, tuple)):
                    array = _ArrayFrame(o, depth, initial_separator)
                    self._path.enter(o)
                    stack.append(array)
                    yield "["
                    # Do not invoke a subclass iterator's __iter__ again when
                    # resuming after a child. Built-in iterators need no wrapper.
                    array.items = (
                        iter(o)
                        if type(o) is list or type(o) is tuple
                        else _iter_custom_array(o)
                    )
                    del array
                elif _is_object(o):
                    obj = _ObjectFrame(o, depth, initial_separator)
                    self._path.enter(o)
                    stack.append(obj)
                    yield "{"
                    obj.items = iter_members(o, options)
                    del obj
                else:
                    fallback = _FallbackFrame(o)
                    self._path.enter(o)
                    stack.append(fallback)
                    del fallback
                    # A replacement occupies the same nesting level.
                    o = self._fallback(o)
                    continue

                # Only descend for a nested container or custom value. All text
                # fragments are yielded directly from this single generator.
                while stack:
                    frame = stack[-1]
                    if isinstance(frame, _ArrayFrame):
                        assert frame.items is not None
                        first, separator, depth = frame.first, frame.separator, frame.depth
                        for item in frame.items:
                            if first:
                                first = False
                                if prefix := layout.before_item(True, depth, defer_after):
                                    yield prefix
                                del prefix
                            else:
                                if separator is None:
                                    separator = layout.before_item(False, depth, defer_after)
                                yield separator
                            if type(item) is int:
                                yield str(item)
                            elif isinstance(item, str):
                                yield quote(item, ensure_ascii=ensure_ascii)
                            elif (
                                token := literal_token(item, allow_nan=allow_nan)
                            ) is not None:
                                yield token
                            else:
                                frame.first = first
                                if separator is not frame.separator:
                                    frame.separator = _cached_separator(separator)
                                o, depth = item, depth + 1
                                break
                        else:
                            if suffix := layout.before_close(first, depth, defer_after):
                                yield suffix
                            yield "]"
                            self._release(stack.pop())
                            continue
                        break
                    if isinstance(frame, _ObjectFrame):
                        assert frame.items is not None
                        first, separator, depth = frame.first, frame.separator, frame.depth
                        for name, value in frame.items:
                            if first:
                                first = False
                                if prefix := layout.before_item(True, depth, defer_after):
                                    yield prefix
                                del prefix
                            else:
                                if separator is None:
                                    separator = layout.before_item(False, depth, defer_after)
                                yield separator
                            yield quote(name, ensure_ascii=ensure_ascii)
                            yield layout.key_separator
                            if type(value) is int:
                                yield str(value)
                            elif isinstance(value, str):
                                yield quote(value, ensure_ascii=ensure_ascii)
                            elif (
                                token := literal_token(value, allow_nan=allow_nan)
                            ) is not None:
                                yield token
                            else:
                                frame.first = first
                                if separator is not frame.separator:
                                    frame.separator = _cached_separator(separator)
                                o, depth = value, depth + 1
                                break
                        else:
                            if suffix := layout.before_close(first, depth, defer_after):
                                yield suffix
                            yield "}"
                            self._release(stack.pop())
                            continue
                        break
                    self._release(stack.pop())
                else:
                    return
        finally:
            while stack:
                self._release(stack.pop())
