"""Smoke-test a non-editable installation using only the standard library."""

import sys
from importlib.metadata import distribution
from importlib.resources import files
from io import StringIO
from pathlib import Path
from typing import get_type_hints

import jsongreipr


def main(expected_version: str) -> None:
    dist = distribution("jsongreipr")
    assert Path(jsongreipr.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())
    assert dist.version == expected_version
    assert dist.metadata["Metadata-Version"] == "2.4"
    assert dist.metadata["Description-Content-Type"].startswith("text/markdown")
    assert "Programming Language :: Python :: Implementation :: CPython" in (
        dist.metadata.get_all("Classifier", [])
    )
    assert dist.metadata["License-Expression"] == "ISC"
    assert "LICENSE" in dist.metadata.get_all("License-File", [])
    assert not dist.requires
    assert files(jsongreipr).joinpath("py.typed").is_file()
    assert set(jsongreipr.__all__) == {"JSONEncoder", "dump", "dumps"}
    assert get_type_hints(jsongreipr.dumps)["return"] is str
    assert get_type_hints(jsongreipr.dump)["return"] is type(None)
    value = {"name": "雪", "data": (1, True, None)}
    expected = '{"name": "雪", "data": [1, true, null]}'
    stream = StringIO()
    jsongreipr.dump(value, stream, ensure_ascii=False)
    encoder = jsongreipr.JSONEncoder(ensure_ascii=False)
    assert stream.getvalue() == jsongreipr.dumps(value, ensure_ascii=False) == expected
    assert encoder.encode(value) == "".join(encoder.iterencode(value)) == expected
    assert not encoder.ensure_ascii
    assert not encoder.allow_nan and not encoder.allow_duplicate_keys
    assert encoder.item_separator == ", " and encoder.key_separator == ": "

    class CustomEncoder(jsongreipr.JSONEncoder):
        def default(self, o: object) -> object:
            if isinstance(o, complex):
                return [o.real, o.imag]
            return super().default(o)

    assert jsongreipr.dumps(1 + 2j, cls=CustomEncoder) == "[1.0, 2.0]"
    custom = CustomEncoder(default=str)
    assert custom.default is str
    assert custom.encode(1 + 2j) == '"(1+2j)"'
    for invalid in (float("nan"), {1: "a", "1": "b"}):
        try:
            jsongreipr.dumps(invalid)
        except ValueError:
            continue
        raise AssertionError("Expected strict JSON defaults")
    print(f"Installed {dist.name} {dist.version} on Python {sys.version.split()[0]}")


if __name__ == "__main__":
    main(sys.argv[1])
