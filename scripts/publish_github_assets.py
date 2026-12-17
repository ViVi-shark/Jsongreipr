"""Attach verified distribution files to an existing GitHub release without overwriting."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from scripts.check_release import validate
from scripts.release_artifacts import checksums

ROOT = Path(__file__).resolve().parents[1]


def gh(*args: str) -> str:
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verified_files(root: Path, artifact: Path) -> dict[str, Path]:
    manifest = artifact / "SHA256SUMS"
    directory = artifact / "dist"
    expected = checksums(root, directory)
    if manifest.is_symlink() or not manifest.is_file():
        raise ValueError("Expected a regular SHA256SUMS file")
    if manifest.read_text(encoding="ascii") != expected:
        raise ValueError("Checksum manifest does not match the archives")
    files = {
        line.split("  ", 1)[1]: directory / line.split("  ", 1)[1]
        for line in expected.splitlines()
    }
    files[manifest.name] = manifest
    return files


class GitHubRelease:
    def __init__(self, repository: str, tag: str) -> None:
        self.repository = repository
        self.tag = tag

    def assets(self) -> set[str]:
        data: dict[str, Any] = json.loads(
            gh(
                "release",
                "view",
                self.tag,
                "--repo",
                self.repository,
                "--json",
                "tagName,isDraft,assets",
            )
        )
        if data["tagName"] != self.tag or data["isDraft"]:
            raise ValueError("Expected an existing published release for the exact tag")
        return {asset["name"] for asset in data["assets"]}

    def verify_asset(self, name: str, local: Path) -> None:
        with tempfile.TemporaryDirectory() as directory:
            downloaded = Path(directory) / name
            gh(
                "release",
                "download",
                self.tag,
                "--repo",
                self.repository,
                "--pattern",
                name,
                "--output",
                str(downloaded),
            )
            if digest(downloaded) != digest(local):
                raise ValueError(f"Existing GitHub asset differs: {name}")

    def attach(self, files: dict[str, Path]) -> None:
        existing = self.assets()
        # Check every collision before uploading any new assets.
        for name in sorted(files.keys() & existing):
            self.verify_asset(name, files[name])
        missing = sorted(files.keys() - existing)
        if missing:
            # Never use --clobber; a concurrent upload must fail safely.
            gh(
                "release",
                "upload",
                self.tag,
                "--repo",
                self.repository,
                *(str(files[name]) for name in missing),
            )
        if not files.keys() <= self.assets():
            raise ValueError("GitHub release is missing expected assets")
        for name, local in files.items():
            self.verify_asset(name, local)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--artifact", type=Path, required=True)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--repository", required=True)
    args = parser.parse_args()
    try:
        validate(args.root, target="github", tag=args.tag, repository=args.repository)
        files = verified_files(args.root, args.artifact)
        GitHubRelease(args.repository, args.tag).attach(files)
    except subprocess.CalledProcessError as exc:
        parser.exit(1, f"GitHub asset upload failed: {exc.stderr or exc}\n")
    except (OSError, ValueError) as exc:
        parser.exit(1, f"GitHub asset upload blocked: {exc}\n")
    print("All GitHub release assets match the verified distribution files")


if __name__ == "__main__":
    main()
