"""Nothing outside scripts/ imports xbbg or blpapi, so the home machine never needs them."""
import ast

from ig_oas.config import ROOT


def bloomberg_imports(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.append(node.module)
    return [n for n in names if n.split(".")[0] in {"xbbg", "blpapi"}]


def test_no_bloomberg_imports_outside_scripts():
    offenders = {}
    for folder in ["ig_oas", "research", "tests"]:
        for f in (ROOT / folder).rglob("*.py"):
            found = bloomberg_imports(f)
            if found:
                offenders[str(f.relative_to(ROOT))] = found
    assert offenders == {}
