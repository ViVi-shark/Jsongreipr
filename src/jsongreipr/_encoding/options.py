"""Immutable encoder options shared across serialization sessions."""

from dataclasses import dataclass

from .formatting import Layout


@dataclass(frozen=True, slots=True, kw_only=True)
class Options:
    skipkeys: bool
    ensure_ascii: bool
    check_circular: bool
    allow_nan: bool
    sort_keys: bool
    allow_duplicate_keys: bool
    indent: int | str | None
    layout: Layout
