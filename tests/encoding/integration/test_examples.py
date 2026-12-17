"""Execute runnable code examples from the public documentation."""

import re
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[3]
_DOCUMENTS = (
    "README.md",
    "docs/jsongreipr-api.md",
    "docs/jsongreipr-extension-guide.md",
    "docs/pypi-readme.md",
)


def _examples() -> list[tuple[str, int, str]]:
    examples: list[tuple[str, int, str]] = []
    for name in _DOCUMENTS:
        document = (_ROOT / name).read_text(encoding="utf-8")
        for index, example in enumerate(
            re.findall(r"```python\n(.*?)\n```", document, re.S), 1
        ):
            examples.append((name, index, example))
    return examples


@pytest.mark.parametrize(
    ("name", "index", "example"),
    [pytest.param(*case, id=f"{case[0]}-{case[1]}") for case in _examples()],
)
def test_documented_example(name: str, index: int, example: str) -> None:
    code = compile(example, f"{name} example {index}", "exec")
    # The API specification includes a declaration rather than a usage example.
    if name == "docs/jsongreipr-api.md" and "class _TextWriter(Protocol):" in example:
        return
    exec(code, {})
