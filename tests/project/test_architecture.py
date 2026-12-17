"""Check dependencies across private packages without importing their modules."""

import ast
from graphlib import TopologicalSorter
from importlib.util import resolve_name
from pathlib import Path

import jsongreipr

_ROOT = "jsongreipr"
_FEATURES = {"_encoding", "_decoding"}


def module_name(path: Path, root: Path) -> str:
    parts = path.relative_to(root).with_suffix("").parts
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join((_ROOT, *parts))


def imports(path: Path, name: str, known: set[str]) -> set[str]:
    """Resolve relative imports from the current module's actual package."""
    package = name if path.name == "__init__.py" else name.rpartition(".")[0]
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = resolve_name("." * node.level + (node.module or ""), package)
            if base != name:
                names.add(base)
            # A from-import can name a submodule or an attribute of the base.
            names.update(
                qualified
                for alias in node.names
                if (qualified := f"{base}.{alias.name}") in known
            )
    return names


def test_import_graph() -> None:
    root = Path(jsongreipr.__file__).parent
    modules = {module_name(path, root): path for path in root.rglob("*.py")}
    known = set(modules)
    graph: TopologicalSorter[str] = TopologicalSorter()
    assert f"{_ROOT}._encoding.api" in known
    assert f"{_ROOT}._encoding.encoder" in known

    for module, path in modules.items():
        dependencies = imports(path, module, known)
        assert not {name.split(".")[0] for name in dependencies} & {"json", "_json"}, module

        internal = {
            name for name in dependencies if name == _ROOT or name.startswith(f"{_ROOT}.")
        }
        assert internal <= known, (module, internal - known)
        graph.add(module, *internal)

        if module == _ROOT:
            continue
        feature = module.split(".")[1]
        for dependency in internal:
            assert dependency != _ROOT, (module, dependency)
            dependency_feature = dependency.split(".")[1]
            if feature in _FEATURES:
                assert dependency_feature in {feature, "_common"}, (module, dependency)
            elif feature == "_common":
                assert dependency_feature == "_common", (module, dependency)
    graph.prepare()
