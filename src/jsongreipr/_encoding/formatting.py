"""Validate formatting options and place separators between accepted items."""

from dataclasses import dataclass

_WHITESPACE = " \t\r\n"


@dataclass(frozen=True, slots=True)
class Layout:
    indent_unit: str | None
    item_separator: str
    key_separator: str

    def _line(self, depth: int) -> str:
        if self.indent_unit is None:
            return ""
        return "\n" + self.indent_unit * depth

    def before_item(self, first: bool, depth: int) -> str:
        return ("" if first else self.item_separator) + self._line(depth + 1)

    def before_close(self, empty: bool, depth: int) -> str:
        return "" if empty else self._line(depth)


def _indent_unit(indent: object) -> str | None:
    if indent is None:
        return None
    if isinstance(indent, int):
        return " " * max(0, int.__index__(indent))
    if not isinstance(indent, str):
        raise TypeError("indent must be an integer, a string, or None")
    unit = str.__str__(indent)
    if unit.strip(_WHITESPACE):
        raise ValueError("indent must contain only JSON whitespace")
    return unit


def _separator(value: object, symbol: str) -> str:
    if not isinstance(value, str):
        raise TypeError("Each separator must be a string")
    text = str.__str__(value)
    if text.strip(_WHITESPACE) != symbol:
        raise ValueError(f"Expected {symbol!r} surrounded only by JSON whitespace")
    return text


def make_layout(indent: object, separators: object) -> Layout:
    """Validate the layout before any output, even for scalar input."""
    unit = _indent_unit(indent)
    if separators is None:
        return Layout(unit, ", " if unit is None else ",", ": ")
    if not isinstance(separators, tuple):
        raise TypeError("separators must be a pair of strings")
    if len(separators) != 2:
        raise ValueError("separators must contain exactly two strings")
    return Layout(unit, _separator(separators[0], ","), _separator(separators[1], ":"))
