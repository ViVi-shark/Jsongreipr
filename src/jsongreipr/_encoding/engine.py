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
        if isinstance(o, str):
            yield quote(o, ensure_ascii=self._options.ensure_ascii)
            return
        token = literal_token(o, allow_nan=self._options.allow_nan)
        if token is not None:
            yield token
            return

        with self._path.track(o):
            if isinstance(o, (list, tuple)):
                yield from self._iter_array(o, depth)
            elif _is_object(o):
                yield from self._iter_object(o, depth)
            else:
                # A replacement occupies the same nesting level as the original.
                yield from self.iter_value(self._fallback(o), depth)

    def _iter_array(self, seq: list[object] | tuple[object, ...], depth: int) -> _Chunks:
        layout = self._options.layout
        yield "["
        first = True
        for item in seq:
            if prefix := layout.before_item(first, depth):
                yield prefix
            first = False
            yield from self.iter_value(item, depth + 1)
        if suffix := layout.before_close(first, depth):
            yield suffix
        yield "]"

    def _iter_object(self, mapping: Mapping[object, object], depth: int) -> _Chunks:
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
                yield from self.iter_value(value, depth + 1)
        if suffix := layout.before_close(first, depth):
            yield suffix
        yield "}"
