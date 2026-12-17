"""Exercise release gates without a repository, PyPI account, or network access."""

import subprocess
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]


def prepare(root: Path, *, version: str, owner: str = "Example", urls: bool = True) -> None:
    text = f"""
[project]
name = "jsongreipr"
version = "{version}"
license = "ISC"
dependencies = []
"""
    if urls:
        text += """
[project.urls]
Repository = "https://github.com/example/jsongreipr"
Issues = "https://github.com/example/jsongreipr/issues"
Changelog = "https://github.com/example/jsongreipr/releases"
"""
    (root / "pyproject.toml").write_text(text, encoding="utf-8")
    (root / "LICENSE").write_text(f"Copyright 2026 {owner}\n", encoding="utf-8")


def gate(
    root: Path, target: str, tag: str, repository: str
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            str(_ROOT / "scripts/check_release.py"),
            "--root",
            str(root),
            "--target",
            target,
            "--tag",
            tag,
            "--repository",
            repository,
        ],
        capture_output=True,
        text=True,
        check=False,
    )


def test_verify_allows_unconfigured_repository(tmp_path: Path) -> None:
    prepare(tmp_path, version="0.1.0rc1", urls=False)
    result = gate(tmp_path, "verify", "v0.1.0rc1", "example/jsongreipr")
    assert result.returncode == 0
    assert "Pending" in result.stdout
    assert gate(tmp_path, "testpypi", "v0.1.0rc1", "example/jsongreipr").returncode != 0


@pytest.mark.parametrize(
    ("version", "target", "tag", "repo", "owner", "success"),
    [
        ("0.1.0rc1", "github", "v0.1.0rc1", "example/jsongreipr", "Example", True),
        ("0.1.0rc1", "github", "v0.1.0rc1", "other/jsongreipr", "Example", False),
        ("0.1.0rc1", "testpypi", "v0.1.0rc1", "example/jsongreipr", "Example", True),
        ("0.1.0rc1", "pypi", "v0.1.0rc1", "example/jsongreipr", "Example", False),
        ("0.1.0", "pypi", "v0.1.0", "example/jsongreipr", "Example", True),
        ("0.1.0", "pypi", "v0.1.1", "example/jsongreipr", "Example", False),
        ("0.1.0", "pypi", "v0.1.0", "other/jsongreipr", "Example", False),
        ("0.1.0", "pypi", "v0.1.0", "example/jsongreipr", "<OWNER>", False),
        ("0.1.0.dev1", "pypi", "v0.1.0.dev1", "example/jsongreipr", "Example", False),
    ],
)
def test_publishing_gates(
    tmp_path: Path, version: str, target: str, tag: str, repo: str, owner: str, success: bool
) -> None:
    prepare(tmp_path, version=version, owner=owner)
    result = gate(tmp_path, target, tag, repo)
    assert (result.returncode == 0) == success


def artifact_command(root: Path, command: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            str(_ROOT / "scripts/release_artifacts.py"),
            command,
            "--root",
            str(root),
            "--dist-dir",
            str(root / "dist"),
            "--manifest",
            str(root / "SHA256SUMS"),
        ],
        capture_output=True,
        text=True,
        check=False,
    )


def test_checksum_manifest_detects_changes_and_extra_artifacts(tmp_path: Path) -> None:
    prepare(tmp_path, version="0.1.0")
    folder = tmp_path / "dist"
    folder.mkdir()
    wheel = folder / "jsongreipr-0.1.0-py3-none-any.whl"
    sdist = folder / "jsongreipr-0.1.0.tar.gz"
    wheel.write_bytes(b"wheel fixture")
    sdist.write_bytes(b"sdist fixture")
    assert artifact_command(tmp_path, "write").returncode == 0
    assert artifact_command(tmp_path, "verify").returncode == 0
    wheel.write_bytes(b"corrupted fixture")
    assert artifact_command(tmp_path, "verify").returncode != 0
    wheel.write_bytes(b"wheel fixture")
    (folder / "extra.whl").write_bytes(b"extra fixture")
    assert artifact_command(tmp_path, "verify").returncode != 0


@pytest.mark.parametrize("marker", [None, b"*", b"unexpected"])
def test_checksum_manifest_handles_uv_gitignore(tmp_path: Path, marker: bytes | None) -> None:
    prepare(tmp_path, version="0.1.0")
    folder = tmp_path / "dist"
    folder.mkdir()
    (folder / "jsongreipr-0.1.0-py3-none-any.whl").write_bytes(b"wheel fixture")
    (folder / "jsongreipr-0.1.0.tar.gz").write_bytes(b"sdist fixture")
    assert artifact_command(tmp_path, "write").returncode == 0
    manifest = (tmp_path / "SHA256SUMS").read_bytes()
    if marker is not None:
        (folder / ".gitignore").write_bytes(marker)
    success = marker in (None, b"*")
    assert (artifact_command(tmp_path, "verify").returncode == 0) == success
    assert (artifact_command(tmp_path, "write").returncode == 0) == success
    assert (tmp_path / "SHA256SUMS").read_bytes() == manifest


def test_checksum_manifest_rejects_hidden_extras_and_marker_directory(tmp_path: Path) -> None:
    prepare(tmp_path, version="0.1.0")
    folder = tmp_path / "dist"
    folder.mkdir()
    (folder / "jsongreipr-0.1.0-py3-none-any.whl").write_bytes(b"wheel fixture")
    (folder / "jsongreipr-0.1.0.tar.gz").write_bytes(b"sdist fixture")
    (folder / ".gitignore").mkdir()
    assert artifact_command(tmp_path, "write").returncode != 0
    (folder / ".gitignore").rmdir()
    (folder / ".gitignore").write_bytes(b"*")
    (folder / ".unexpected").write_bytes(b"extra fixture")
    assert artifact_command(tmp_path, "write").returncode != 0
