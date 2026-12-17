"""Verify GitHub asset publishing without credentials or network access."""

import json
from pathlib import Path

import pytest
from scripts import publish_github_assets as publisher
from scripts.release_artifacts import checksums

_TAG = "v0.1.0rc2"
_REPOSITORY = "example/jsongreipr"


@pytest.fixture
def files(tmp_path: Path) -> dict[str, Path]:
    root = tmp_path / "project"
    root.mkdir()
    (root / "pyproject.toml").write_text(
        '[project]\nname="jsongreipr"\nversion="0.1.0rc2"\n', encoding="utf-8"
    )
    artifact = tmp_path / "artifact"
    dist = artifact / "dist"
    dist.mkdir(parents=True)
    (dist / "jsongreipr-0.1.0rc2-py3-none-any.whl").write_bytes(b"wheel")
    (dist / "jsongreipr-0.1.0rc2.tar.gz").write_bytes(b"sdist")
    (artifact / "SHA256SUMS").write_text(checksums(root, dist), encoding="ascii")
    return publisher.verified_files(root, artifact)


class FakeGitHub:
    def __init__(self, *, tag: str = _TAG, draft: bool = False) -> None:
        self.tag = tag
        self.draft = draft
        self.assets: dict[str, bytes] = {}
        self.uploads: list[str] = []
        self.corrupt_upload = False

    def __call__(self, *args: str) -> str:
        assert args[:1] == ("release",)
        assert args[2:5] == (_TAG, "--repo", _REPOSITORY)
        if args[1] == "view":
            return json.dumps(
                {
                    "tagName": self.tag,
                    "isDraft": self.draft,
                    "assets": [{"name": name} for name in self.assets],
                }
            )
        if args[1] == "download":
            assert args[5] == "--pattern" and args[7] == "--output"
            Path(args[8]).write_bytes(self.assets[args[6]])
        elif args[1] == "upload":
            assert "--clobber" not in args
            for path in map(Path, args[5:]):
                assert path.name not in self.assets
                self.uploads.append(path.name)
                self.assets[path.name] = (
                    b"corrupt" if self.corrupt_upload else path.read_bytes()
                )
        else:
            pytest.fail(f"Unexpected command: {args}")
        return ""


def test_attach_and_idempotent_retry(
    files: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeGitHub()
    monkeypatch.setattr(publisher, "gh", fake)
    release = publisher.GitHubRelease(_REPOSITORY, _TAG)
    release.attach(files)
    assert set(fake.uploads) == files.keys()
    assert fake.assets == {name: path.read_bytes() for name, path in files.items()}
    fake.uploads.clear()
    release.attach(files)
    assert fake.uploads == []


def test_resume_partial_upload(files: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeGitHub()
    fake.assets["SHA256SUMS"] = files["SHA256SUMS"].read_bytes()
    monkeypatch.setattr(publisher, "gh", fake)
    publisher.GitHubRelease(_REPOSITORY, _TAG).attach(files)
    assert set(fake.uploads) == files.keys() - {"SHA256SUMS"}


def test_reject_conflict_before_upload(
    files: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeGitHub()
    fake.assets["SHA256SUMS"] = b"different"
    monkeypatch.setattr(publisher, "gh", fake)
    with pytest.raises(ValueError, match="Existing GitHub asset differs"):
        publisher.GitHubRelease(_REPOSITORY, _TAG).attach(files)
    assert fake.uploads == []


@pytest.mark.parametrize(("tag", "draft"), [("v0.1.0", False), (_TAG, True)])
def test_reject_wrong_or_draft_release(
    files: dict[str, Path], monkeypatch: pytest.MonkeyPatch, tag: str, draft: bool
) -> None:
    fake = FakeGitHub(tag=tag, draft=draft)
    monkeypatch.setattr(publisher, "gh", fake)
    with pytest.raises(ValueError, match="published release for the exact tag"):
        publisher.GitHubRelease(_REPOSITORY, _TAG).attach(files)
    assert fake.uploads == []


def test_detect_corruption_after_upload(
    files: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeGitHub()
    fake.corrupt_upload = True
    monkeypatch.setattr(publisher, "gh", fake)
    with pytest.raises(ValueError, match="Existing GitHub asset differs"):
        publisher.GitHubRelease(_REPOSITORY, _TAG).attach(files)


def test_manifest_rejected_before_upload(files: dict[str, Path], tmp_path: Path) -> None:
    files["SHA256SUMS"].write_bytes(b"bad manifest")
    with pytest.raises(ValueError, match="Checksum manifest does not match"):
        publisher.verified_files(tmp_path / "project", tmp_path / "artifact")
