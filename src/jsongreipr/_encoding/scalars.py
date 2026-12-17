"""Render JSON literals and numbers for both values and member names."""

import math


def literal_token(o: object, *, allow_nan: bool) -> str | None:
    """Return a token, or None when the object is not a literal or number."""
    if o is None:
        return "null"
    if o is True:
        return "true"
    if o is False:
        return "false"
    if isinstance(o, int):
        return int.__repr__(o)
    if not isinstance(o, float):
        return None

    # Numeric subclasses may override their display or conversion methods.
    value = float.__float__(o)
    if math.isfinite(value):
        return float.__repr__(value)
    if not allow_nan:
        raise ValueError("Non-finite floats are not permitted in JSON")
    if math.isnan(value):
        return "NaN"
    return "-Infinity" if value < 0 else "Infinity"
