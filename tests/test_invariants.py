"""The eval toolbox never imports the simulated world (invariant 1 in AGENTS.md), and settings agree."""

import ast
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "vel"


def imports(path: Path) -> set[str]:
    out = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            out |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            out.add(node.module)
    return out


def test_evals_never_import_the_world():
    offenders = []
    for f in (SRC / "evals").rglob("*.py"):
        bad = [m for m in imports(f) if m.startswith(("vel.world", "vel.lab"))]
        if bad:
            offenders.append(f"{f.name}: {bad}")
    assert offenders == []


def test_world_and_evals_list_the_same_skills():
    world = yaml.safe_load((ROOT / "configs" / "world.yml").read_text())["skills"]
    evals = yaml.safe_load((ROOT / "configs" / "evals.yml").read_text())["skills"]
    assert list(world) == list(evals)
    # On dev the product team's weights are right; the limits section in the README says this is assumed.
    assert all(world[s]["product_weight"] == evals[s]["product_weight"] for s in world)


def test_claims_are_well_formed():
    claims = yaml.safe_load((ROOT / "configs" / "claims.yml").read_text())["claims"]
    assert len({c["id"] for c in claims}) == len(claims)
    for c in claims:
        assert any(root in c["check"] for root in ("design.", "cmp.", "monitor."))


def test_readme_is_generated():
    readme = ROOT / "README.md"
    if readme.exists():
        assert "{{" not in readme.read_text()
