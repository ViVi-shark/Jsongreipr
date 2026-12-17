"""Install a released wheel from its intended index and verify its exact bytes."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from scripts.check_release import load_project, validate
from scripts.release_artifacts import digest, verified_files

ROOT = Path(__file__).resolve().parents[1]
INDEX_URLS = {
    "testpypi": "https://test.pypi.org/simple/",
    "pypi": "https://pypi.org/simple/",
}


def pinned_requirement(root: Path, artifact: Path) -> tuple[str, str]:
    files = verified_files(root, artifact)
    project = load_project(root)
    version: str = project["version"]
    name: str = project["name"]
    wheel = files[f"{name}-{version}-py3-none-any.whl"]
    return version, f"{name}=={version} --hash=sha256:{digest(wheel)}\n"


def install_and_check(root: Path, artifact: Path, target: str) -> None:
    version, requirement = pinned_requirement(root, artifact)
    index = INDEX_URLS[target]
    # Avoid inheriting other indexes, credentials, or pip settings from the runner.
    env = {key: value for key, value in os.environ.items() if not key.startswith("PIP_")}
    env["PIP_CONFIG_FILE"] = os.devnull
    with tempfile.TemporaryDirectory(prefix="jsongreipr-published-") as directory:
        work = Path(directory)
        venv = work / "venv"
        subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True, cwd=work)
        python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        requirements = work / "requirements.txt"
        requirements.write_text(requirement, encoding="ascii")
        command = [
            str(python),
            "-I",
            "-m",
            "pip",
            "install",
            "--no-input",
            "--disable-pip-version-check",
            "--no-cache-dir",
            "--index-url",
            index,
            "--only-binary=:all:",
            "--no-deps",
            "--require-hashes",
            "--timeout",
            "20",
            "--retries",
            "1",
            "-r",
            str(requirements),
        ]
        # Registry indexing can briefly lag behind a successful upload.
        for attempt in range(5):
            result = subprocess.run(command, check=False, cwd=work, env=env)
            if result.returncode == 0:
                break
            if attempt == 4:
                result.check_returncode()
            time.sleep(10)
        subprocess.run(
            [str(python), "-I", str(root / "scripts/check_install.py"), version],
            check=True,
            cwd=work,
            env=env,
        )
    print(f"Verified {version} from {index} with the exact wheel SHA-256")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact", required=True, type=Path)
    parser.add_argument("--target", required=True, choices=tuple(INDEX_URLS))
    parser.add_argument("--tag", required=True)
    parser.add_argument("--repository", required=True)
    args = parser.parse_args()
    validate(ROOT, target=args.target, tag=args.tag, repository=args.repository)
    install_and_check(ROOT, args.artifact, args.target)


if __name__ == "__main__":
    main()
