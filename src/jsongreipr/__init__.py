"""Public interface for the Jsongreipr JSON serializer."""

from ._encoding.api import dump, dumps
from ._encoding.encoder import JSONEncoder

__all__ = ["JSONEncoder", "dump", "dumps"]
