"""Track only the objects on the current traversal path."""


class ActivePath:
    def __init__(self, enabled: bool) -> None:
        self._active: dict[int, object] | None = {} if enabled else None

    def enter(self, o: object) -> None:
        active = self._active
        if active is not None:
            identity = id(o)
            if identity in active:
                raise ValueError("Circular reference detected")
            # A strong reference prevents ID reuse during custom conversions.
            active[identity] = o

    def leave(self, o: object) -> None:
        active = self._active
        if active is not None:
            del active[id(o)]
