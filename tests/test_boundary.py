import ast
from pathlib import Path

CORE = Path(__file__).resolve().parents[1] / "src" / "fusion" / "core"


def test_core_never_imports_world_or_lab():
    bad = []
    for f in CORE.glob("*.py"):
        for node in ast.walk(ast.parse(f.read_text())):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""] if isinstance(node, ast.ImportFrom) else []
            bad += [f"{f.name}: {n}" for n in names if n.startswith(("fusion.world", "fusion.lab"))]
    assert not bad
