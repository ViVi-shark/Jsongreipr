"""Track only the objects on the current traversal path."""

from collections.abc import Iterator
from contextlib import contextmanager


class ActivePath:
    def __init__(self, enabled: bool) -> None:
        self._active: dict[int, object] | None = {} if enabled else None

    @contextmanager
    def track(self, o: object) -> Iterator[None]:
        active = self._active
        if active is None:
            yield
            return
        identity = id(o)
        if identity in active:
            raise ValueError("Circular reference detected")
        # A strong reference prevents ID reuse during custom conversions.
        active[identity] = o
        try:
            yield
        finally:
            del active[identity]
