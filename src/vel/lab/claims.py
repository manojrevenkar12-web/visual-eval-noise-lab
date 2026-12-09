"""Claims are written before the held-out run, then checked against it exactly once.

A claim is a comparison of two terms. A term is a sum of numbers and paths into the results (for example
`design.platform.harmful_ships` or `cmp.arena.right.lo`), or a path times a number.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any

from vel import config

_CMP = re.compile(r"^(.+?)\s*(<=|>=|==|<|>)\s*(.+)$")


@dataclass(frozen=True)
class ClaimResult:
    id: str
    text: str
    check: str
    holds: bool
    lhs: float
    rhs: float


def _lookup(results: dict[str, Any], path: str) -> float:
    head, *rest = path.split(".")
    if head == "design":
        node: Any = next(d for d in results["designs"] if d["name"] == rest[0])
        rest = rest[1:]
    elif head == "cmp":
        node = results["comparisons"][rest[0]]
        rest = rest[1:]
    elif head == "monitor":
        node = next(d for d in results["monitor"]["designs"] if d["name"] == rest[0])
        rest = rest[1:]
    else:
        raise KeyError(f"unknown root {head} in {path}")
    for part in rest:
        node = node[part]
    return float(node)


def _product(results: dict[str, Any], text: str) -> float:
    value = 1.0
    for factor in (f.strip() for f in text.split("*")):
        try:
            value *= float(factor)
        except ValueError:
            value *= _lookup(results, factor)
    return value


def _term(results: dict[str, Any], text: str) -> float:
    """A sum of products: `a.b + 0.08`, `x.y - 0.05`, `p.q * 2`. Signs need spaces around them."""
    parts = re.split(r"\s+([+-])\s+", text.strip())
    total = _product(results, parts[0])
    for sign, part in zip(parts[1::2], parts[2::2], strict=True):
        total += _product(results, part) if sign == "+" else -_product(results, part)
    return total


def evaluate(results: dict[str, Any], claims: list[dict[str, str]] | None = None) -> list[ClaimResult]:
    claims = claims if claims is not None else config.load("claims")["claims"]
    out = []
    for c in claims:
        m = _CMP.match(c["check"])
        if not m:
            raise ValueError(f"bad check in {c['id']}")
        lhs, op, rhs = _term(results, m.group(1)), m.group(2), _term(results, m.group(3))
        holds = {"<=": lhs <= rhs, ">=": lhs >= rhs, "==": lhs == rhs, "<": lhs < rhs, ">": lhs > rhs}[op]
        out.append(ClaimResult(c["id"], c["text"], c["check"], bool(holds), lhs, rhs))
    return out


def as_dicts(results: list[ClaimResult]) -> list[dict[str, Any]]:
    return [asdict(r) for r in results]
