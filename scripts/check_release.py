"""Validate release metadata and block publishing when setup is incomplete."""

from __future__ import annotations

import argparse
import re
import tomllib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
_VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+(?:(?:a|b|rc)[0-9]+|\.dev[0-9]+)?")
_REPOSITORY = re.compile(r"[A-Za-z0-9-]+/[A-Za-z0-9._-]+")


def load_project(root: Path) -> dict[str, Any]:
    project: dict[str, Any] = tomllib.loads(
        (root / "pyproject.toml").read_text(encoding="utf-8")
    )["project"]
    return project


def validate(root: Path, *, target: str, tag: str | None, repository: str | None) -> list[str]:
    """Return unresolved publishing requirements, raising for invalid candidates."""
    project = load_project(root)
    version = project.get("version")
    if not isinstance(version, str) or _VERSION.fullmatch(version) is None:
        raise ValueError("Expected a numeric release, pre-release, or development version")
    if project.get("name") != "jsongreipr" or project.get("license") != "ISC":
        raise ValueError("Unexpected distribution name or license")
    if project.get("dependencies") != []:
        raise ValueError("The release must have no runtime dependencies")
    if tag is not None and tag != f"v{version}":
        raise ValueError(f"Expected tag v{version}, received {tag}")
    if target not in {"verify", "github", "testpypi", "pypi"}:
        raise ValueError("Unknown release target")

    pending: list[str] = []
    license_text = (root / "LICENSE").read_text(encoding="utf-8")
    match = re.search(r"^Copyright [0-9]{4} (.+)$", license_text, re.MULTILINE)
    if match is None or not match[1].strip() or any(c in match[1] for c in "<>"):
        pending.append("Set the copyright holder in LICENSE")

    urls = project.get("urls", {})
    expected = f"https://github.com/{repository}" if repository else None
    if repository is None or _REPOSITORY.fullmatch(repository) is None:
        pending.append("Specify the actual GitHub repository (owner/name)")
    elif (
        urls.get("Repository") != expected
        or urls.get("Issues") != f"{expected}/issues"
        or urls.get("Changelog") != f"{expected}/releases"
    ):
        pending.append("Set matching Repository, Issues, and Changelog project URLs")

    if target != "verify":
        if tag is None:
            pending.append("Publishing requires a matching version tag")
        if target == "pypi" and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version) is None:
            pending.append("Production publishing requires a final version")
        if pending:
            raise ValueError("; ".join(pending))

    return pending


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument(
        "--target", choices=("verify", "github", "testpypi", "pypi"), default="verify"
    )
    parser.add_argument("--tag")
    parser.add_argument("--repository")
    args = parser.parse_args()
    try:
        pending = validate(
            args.root, target=args.target, tag=args.tag, repository=args.repository
        )
    except ValueError as exc:
        parser.exit(1, f"Release blocked: {exc}\n")
    for item in pending:
        print(f"Pending: {item}")
    print(f"Release preflight passed ({args.target})")


if __name__ == "__main__":
    main()
