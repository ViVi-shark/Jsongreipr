"""Reusable JSON encoder and extension points."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from itertools import islice

from .engine import Session
from .formatting import make_layout
from .options import Options

_Default = Callable[[object], object]
_JOIN_BATCH_SIZE = 1024


class JSONEncoder:
    """Serialize Python values with a reusable set of options."""

    def __init__(
        self,
        *,
        skipkeys: bool = False,
        ensure_ascii: bool = True,
        check_circular: bool = True,
        allow_nan: bool = False,
        sort_keys: bool = False,
        indent: int | str | None = None,
        separators: tuple[str, str] | None = None,
        default: _Default | None = None,
        allow_duplicate_keys: bool = False,
    ) -> None:
        self._options = Options(
            skipkeys=skipkeys,
            ensure_ascii=ensure_ascii,
            check_circular=check_circular,
            allow_nan=allow_nan,
            sort_keys=sort_keys,
            allow_duplicate_keys=allow_duplicate_keys,
            indent=indent,
            layout=make_layout(indent, separators),
        )
        if default is not None:
            # Match the standard encoder: an explicit callback shadows the method.
            self.default = default  # type: ignore[method-assign, assignment]

    @property
    def skipkeys(self) -> bool:
        """Whether unsupported object keys are skipped."""
        return self._options.skipkeys

    @property
    def ensure_ascii(self) -> bool:
        """Whether non-ASCII characters are escaped."""
        return self._options.ensure_ascii

    @property
    def check_circular(self) -> bool:
        """Whether the active traversal path is checked for cycles."""
        return self._options.check_circular

    @property
    def allow_nan(self) -> bool:
        """Whether non-finite floats are permitted."""
        return self._options.allow_nan

    @property
    def sort_keys(self) -> bool:
        """Whether object keys are sorted before conversion."""
        return self._options.sort_keys

    @property
    def allow_duplicate_keys(self) -> bool:
        """Whether repeated JSON object names are permitted."""
        return self._options.allow_duplicate_keys

    @property
    def indent(self) -> int | str | None:
        """Return the indentation argument supplied at initialization."""
        return self._options.indent

    @property
    def item_separator(self) -> str:
        """Return the effective separator between array or object items."""
        return self._options.layout.item_separator

    @property
    def key_separator(self) -> str:
        """Return the effective separator between an object name and value."""
        return self._options.layout.key_separator

    def encode(self, o: object) -> str:
        """Return the complete JSON document for a value."""
        chunks = self.iterencode(o)
        # Preserve the original join semantics of custom encoder extensions.
        if type(self) is not JSONEncoder or "iterencode" in self.__dict__:
            return "".join(chunks)
        batch = list(islice(chunks, _JOIN_BATCH_SIZE))
        if len(batch) < _JOIN_BATCH_SIZE:
            return "".join(batch)
        parts = ["".join(batch)]
        # Retain aggregated text rather than every individual scalar fragment.
        while batch := list(islice(chunks, _JOIN_BATCH_SIZE)):
            parts.append("".join(batch))
        return "".join(parts)

    def iterencode(self, o: object) -> Iterator[str]:
        """Yield the JSON text in chunks."""
        return Session(self._options, self.default).iter_value(o, 0)

    def default(self, o: object) -> object:
        """Provide a conversion hook for otherwise unsupported values."""
        raise TypeError(f"Object of type {type(o).__name__} is not JSON serializable")
