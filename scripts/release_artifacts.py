"""Create or verify the checksum manifest for exactly the expected archives."""

import argparse
import hashlib
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def checksums(root: Path, directory: Path) -> str:
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    name, version = project["name"], project["version"]
    expected = {
        f"{name}-{version}-py3-none-any.whl",
        f"{name}-{version}.tar.gz",
    }
    entries = {path.name for path in directory.iterdir()}
    # uv may create this exact housekeeping file in a fresh output directory.
    # Never accept arbitrary hidden files, directories, or symbolic links.
    if ".gitignore" in entries:
        marker = directory / ".gitignore"
        if marker.is_symlink() or not marker.is_file() or marker.read_bytes() != b"*":
            raise ValueError("Unexpected dist/.gitignore contents or file type")
        entries.remove(".gitignore")
    if entries != expected:
        raise ValueError(f"Expected only {sorted(expected)}, got {sorted(entries)}")
    lines = []
    for filename in sorted(expected):
        archive = directory / filename
        if not archive.is_file() or archive.is_symlink():
            raise ValueError(f"Not a regular archive: {filename}")
        lines.append(f"{digest(archive)}  {filename}\n")
    return "".join(lines)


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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("write", "verify"))
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--dist-dir", type=Path, default=ROOT / "dist")
    parser.add_argument("--manifest", type=Path, default=ROOT / "SHA256SUMS")
    args = parser.parse_args()
    try:
        manifest = checksums(args.root, args.dist_dir)
        if args.command == "write":
            args.manifest.write_text(manifest, encoding="ascii", newline="\n")
        elif args.manifest.read_text(encoding="ascii") != manifest:
            raise ValueError("Checksum manifest does not match the archives")
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Artifact check failed: {exc}\n")
    print(f"Artifact manifest {args.command}: successful")


if __name__ == "__main__":
    main()
