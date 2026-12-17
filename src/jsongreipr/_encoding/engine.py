"""Walk Python values and yield text fragments for one serialization."""

import builtins
from collections.abc import Callable, Generator, Mapping
from contextlib import closing
from typing import TypeGuard

from .members import iter_members
from .options import Options
from .scalars import literal_token
from .state import ActivePath
from .strings import quote

_Chunks = Generator[str, None, None]
_Steps = Generator[str | tuple[object, int], None, None]
_OBJECT_TYPES = (dict, getattr(builtins, "frozendict", dict))


def _is_object(value: object) -> TypeGuard[Mapping[object, object]]:
    return isinstance(value, _OBJECT_TYPES)


class Session:
    """Isolate traversal state even when two iterators share an encoder."""

    def __init__(self, options: Options, fallback: Callable[[object], object]) -> None:
        self._options = options
        self._fallback = fallback
        self._path = ActivePath(options.check_circular)

    def iter_value(self, o: object, depth: int) -> _Chunks:
        # Each paused generator yields text or a child and its nesting depth.
        stack: list[_Steps] = []
        try:
            while True:
                if isinstance(o, str):
                    yield quote(o, ensure_ascii=self._options.ensure_ascii)
                elif (token := literal_token(o, allow_nan=self._options.allow_nan)) is not None:
                    yield token
                else:
                    stack.append(self._iter_nested(o, depth))

                # Resume the nearest parent with remaining work.
                while stack:
                    for step in stack[-1]:
                        if isinstance(step, str):
                            yield step
                        else:
                            o, depth = step
                            break
                    else:
                        stack.pop()
                        continue
                    break
                else:
                    return
        finally:
            while stack:
                stack.pop().close()

    def _iter_nested(self, o: object, depth: int) -> _Steps:
        with self._path.track(o):
            if isinstance(o, (list, tuple)):
                yield from self._iter_array(o, depth)
            elif _is_object(o):
                yield from self._iter_object(o, depth)
            else:
                # A replacement occupies the same nesting level as the original.
                yield self._fallback(o), depth

    def _iter_array(self, seq: list[object] | tuple[object, ...], depth: int) -> _Steps:
        layout = self._options.layout
        yield "["
        first = True
        for item in seq:
            if prefix := layout.before_item(first, depth):
                yield prefix
            first = False
            yield item, depth + 1
        if suffix := layout.before_close(first, depth):
            yield suffix
        yield "]"

    def _iter_object(self, mapping: Mapping[object, object], depth: int) -> _Steps:
        layout = self._options.layout
        yield "{"
        first = True
        with closing(iter_members(mapping, self._options)) as members:
            for name, value in members:
                if prefix := layout.before_item(first, depth):
                    yield prefix
                first = False
                yield quote(name, ensure_ascii=self._options.ensure_ascii)
                yield layout.key_separator
                yield value, depth + 1
        if suffix := layout.before_close(first, depth):
            yield suffix
        yield "}"
