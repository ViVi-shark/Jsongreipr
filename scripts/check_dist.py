"""Install each local archive in its own empty environment and verify the result."""

import os
import subprocess
import sys
import tarfile
import tomllib
import zipfile
from email.parser import BytesParser
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "jsongreipr"


def read_tar_file(archive: tarfile.TarFile, member: tarfile.TarInfo) -> bytes:
    stream = archive.extractfile(member)
    if stream is None:
        raise ValueError(f"Cannot read {member.name}")
    with stream:
        return stream.read()


def verify_contents(archive: Path, version: str) -> None:
    """Check the files that must survive both distribution formats."""
    source = ROOT / "src"
    package_files = {
        file.relative_to(source).as_posix(): file.read_bytes()
        for file in (source / PACKAGE).rglob("*")
        if file.is_file() and (file.suffix == ".py" or file.name == "py.typed")
    }
    license_text = (ROOT / "LICENSE").read_bytes()
    if archive.suffix == ".whl":
        with zipfile.ZipFile(archive) as wheel:
            names = wheel.namelist()
            installed_files = {
                name: wheel.read(name)
                for name in names
                if name.startswith(f"{PACKAGE}/") and not name.endswith("/")
            }
            missing: set[str] = set()
            dist_info = f"{PACKAGE}-{version}.dist-info"
            metadata = BytesParser().parsebytes(wheel.read(f"{dist_info}/WHEEL"))
            if metadata.get("Root-Is-Purelib") != "true" or metadata.get_all("Tag") != [
                "py3-none-any"
            ]:
                raise ValueError(f"Expected a universal pure Python wheel: {archive.name}")
            contents = wheel.read(f"{dist_info}/licenses/LICENSE")
    else:
        base = f"{PACKAGE}-{version}/"
        with tarfile.open(archive, "r:gz") as sdist:
            names = sdist.getnames()
            prefix = base + "src/"
            installed_files = {
                member.name.removeprefix(prefix): read_tar_file(sdist, member)
                for member in sdist.getmembers()
                if member.isfile() and member.name.startswith(prefix + PACKAGE + "/")
            }
            required = [
                base + name
                for name in (
                    "pyproject.toml",
                    "README.md",
                    "uv.lock",
                    "docs/pypi-readme.md",
                    "CHANGELOG.md",
                    "SECURITY.md",
                    "docs/release-guide.md",
                )
            ]
            missing = set(required) - set(names)
            license_file = sdist.extractfile(base + "LICENSE")
            if license_file is None:
                raise ValueError("Missing license in sdist")
            contents = license_file.read()

    if missing or contents != license_text:
        raise ValueError(
            f"Archive contents do not match the project: {archive.name}, {missing}"
        )
    if installed_files != package_files:
        different = {
            name
            for name in installed_files.keys() | package_files.keys()
            if installed_files.get(name) != package_files.get(name)
        }
        raise ValueError(f"Package files differ in {archive.name}: {sorted(different)}")
    if any({".venv", ".work", "__pycache__", ".git"} & set(Path(n).parts) for n in names):
        raise ValueError(f"Local files leaked into {archive.name}")


def verify_install(archive: Path, version: str) -> None:
    """Run runtime and type checks outside the checkout."""
    with TemporaryDirectory(prefix="jsongreipr-") as tmp:
        env = Path(tmp) / "venv"
        python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        subprocess.run(
            ["uv", "venv", "--no-project", "--python", sys.executable, str(env)],
            cwd=tmp,
            check=True,
        )
        subprocess.run(
            ["uv", "pip", "install", "--python", str(python), "--no-deps", str(archive)],
            cwd=tmp,
            check=True,
        )
        subprocess.run(
            [str(python), "-I", str(ROOT / "scripts" / "check_install.py"), version],
            cwd=tmp,
            check=True,
        )
        subprocess.run(
            [
                sys.executable,
                "-m",
                "mypy",
                "--strict",
                "--python-executable",
                str(python),
                *[str(path) for path in sorted((ROOT / "tests").glob("*/typing/*.py"))],
            ],
            cwd=tmp,
            check=True,
        )


def main() -> None:
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    version = data["project"]["version"]
    for suffix in ("-py3-none-any.whl", ".tar.gz"):
        archive = ROOT / "dist" / f"{PACKAGE}-{version}{suffix}"
        print(f"Checking {archive.name}", flush=True)
        verify_contents(archive, version)
        verify_install(archive, version)


if __name__ == "__main__":
    main()
