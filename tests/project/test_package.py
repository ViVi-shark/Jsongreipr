"""Verify the installed package and distribution metadata."""

import tomllib
from importlib.metadata import distribution
from importlib.resources import files
from pathlib import Path

import jsongreipr


def test_exports() -> None:
    assert set(jsongreipr.__all__) == {"JSONEncoder", "dump", "dumps"}
    for name in jsongreipr.__all__:
        assert callable(getattr(jsongreipr, name))


def test_type_marker() -> None:
    assert files(jsongreipr).joinpath("py.typed").is_file()


def test_distribution_metadata() -> None:
    project_file = Path(__file__).resolve().parents[2] / "pyproject.toml"
    project = tomllib.loads(project_file.read_text(encoding="utf-8"))["project"]
    dist = distribution("jsongreipr")
    assert dist.version == project["version"]
    assert dist.metadata["Requires-Python"] == project["requires-python"]
    assert dist.metadata["Summary"] == project["description"]
    assert dist.metadata["Description-Content-Type"].startswith("text/markdown")
    assert set(dist.metadata.get_all("Classifier", [])) == set(project["classifiers"])
    assert dist.metadata["License-Expression"] == "ISC"
    assert "LICENSE" in dist.metadata.get_all("License-File", [])
    assert not dist.requires
