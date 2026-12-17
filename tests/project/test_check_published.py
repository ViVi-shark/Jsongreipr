"""Test index verification without downloading or installing remote files."""

import hashlib
import os
import subprocess
from pathlib import Path

import pytest
from scripts import check_published
from scripts.release_artifacts import checksums


@pytest.fixture
def artifact(tmp_path: Path) -> Path:
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname="jsongreipr"\nversion="0.1.0rc3"\n', encoding="utf-8"
    )
    dist = tmp_path / "artifact" / "dist"
    dist.mkdir(parents=True)
    (dist / "jsongreipr-0.1.0rc3-py3-none-any.whl").write_bytes(b"wheel")
    (dist / "jsongreipr-0.1.0rc3.tar.gz").write_bytes(b"sdist")
    (dist.parent / "SHA256SUMS").write_text(checksums(tmp_path, dist), encoding="ascii")
    return dist.parent


def test_exact_requirement(tmp_path: Path, artifact: Path) -> None:
    version, requirement = check_published.pinned_requirement(tmp_path, artifact)
    assert version == "0.1.0rc3"
    assert (
        requirement
        == f"jsongreipr=={version} --hash=sha256:{hashlib.sha256(b'wheel').hexdigest()}\n"
    )
    (artifact / "dist/jsongreipr-0.1.0rc3-py3-none-any.whl").write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="Checksum manifest does not match"):
        check_published.pinned_requirement(tmp_path, artifact)


@pytest.mark.parametrize("target", ["pypi", "testpypi"])
def test_clean_install_and_retry(
    tmp_path: Path, artifact: Path, monkeypatch: pytest.MonkeyPatch, target: str
) -> None:
    commands: list[list[str]] = []
    delays: list[float] = []
    monkeypatch.setenv("PIP_EXTRA_INDEX_URL", "https://different.example/simple/")

    def fake_run(
        command: list[str], *, check: bool, cwd: Path, env: dict[str, str] | None = None
    ) -> subprocess.CompletedProcess[str]:
        commands.append(command)
        assert cwd != tmp_path
        if "install" in command:
            assert env is not None and "PIP_EXTRA_INDEX_URL" not in env
            assert env["PIP_CONFIG_FILE"] == os.devnull
            assert check_published.INDEX_URLS[target] in command
            assert "--require-hashes" in command
            assert "--no-deps" in command
            assert "--only-binary=:all:" in command
            assert "--no-cache-dir" in command
            assert not check
            requirements = Path(command[-1]).read_text(encoding="ascii")
            assert requirements.startswith("jsongreipr==0.1.0rc3 --hash=sha256:")
            return subprocess.CompletedProcess(command, int(len(commands) == 2))
        assert check
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr("scripts.check_published.subprocess.run", fake_run)
    monkeypatch.setattr("scripts.check_published.time.sleep", delays.append)
    check_published.install_and_check(tmp_path, artifact, target)
    assert delays == [10]
    assert commands[0][1:3] == ["-m", "venv"]
    assert commands[1] == commands[2]
    assert commands[-1][-2:] == [str(tmp_path / "scripts/check_install.py"), "0.1.0rc3"]


def test_failed_install_does_not_run_smoke_test(
    tmp_path: Path, artifact: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    commands: list[list[str]] = []

    def fake_run(
        command: list[str], *, check: bool, cwd: Path, env: dict[str, str] | None = None
    ) -> subprocess.CompletedProcess[str]:
        commands.append(command)
        return subprocess.CompletedProcess(command, int("install" in command))

    monkeypatch.setattr("scripts.check_published.subprocess.run", fake_run)
    monkeypatch.setattr("scripts.check_published.time.sleep", lambda _: None)
    with pytest.raises(subprocess.CalledProcessError):
        check_published.install_and_check(tmp_path, artifact, "testpypi")
    assert len(commands) == 6
    assert all("install" in command for command in commands[1:])
