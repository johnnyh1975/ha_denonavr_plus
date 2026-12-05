"""Every repair issue about one receiver carries that receiver's entry id.

WHY (from Roomba+, where it happened). Four repair issues had one id for
every robot; with two of them, one robot's check cleared or replaced the
other's notice. Nothing failed: each test built one device. Here a
household with an AVR-X2600H and an AVR-X2000 has two receivers.

WHAT IT CHECKS. Every call to `async_create_issue` in the package. The
issue id -- the third positional argument or `issue_id=` -- passes when
its expression mentions `entry_id`, directly, through the local names it
is built from, or through a method, property or attribute of the same
class (`self._issue_id`). An issue about no single receiver goes on
`NOT_PER_RECEIVER` with the reason.
"""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "custom_components" / "denonavr_plus"

#: Issues that are about no single receiver, keyed "module.function".
NOT_PER_RECEIVER: dict[str, str] = {}

_MAX_DEPTH = 4


def _issue_id_arg(call: ast.Call) -> ast.expr | None:
    for keyword in call.keywords:
        if keyword.arg == "issue_id":
            return keyword.value
    return call.args[2] if len(call.args) >= 3 else None


def _assignments(func: ast.AST) -> dict[str, list[ast.expr]]:
    found: dict[str, list[ast.expr]] = {}
    for node in ast.walk(func):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    found.setdefault(target.id, []).append(node.value)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value:
            found.setdefault(node.target.id, []).append(node.value)
    return found


def _members(cls: ast.ClassDef) -> dict[str, list[ast.expr]]:
    """`self.<name>` -> what it can be: a method's returns, or values assigned to it."""

    found: dict[str, list[ast.expr]] = {}
    for item in cls.body:
        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for node in ast.walk(item):
                if isinstance(node, ast.Return) and node.value is not None:
                    found.setdefault(item.name, []).append(node.value)
    for node in ast.walk(cls):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name) and target.value.id == "self":
                    found.setdefault(target.attr, []).append(node.value)
    return found


def _mentions_entry(
    expr: ast.expr,
    names: dict[str, list[ast.expr]],
    depth: int = 0,
    members: dict[str, list[ast.expr]] | None = None,
) -> bool:
    if "entry_id" in ast.unparse(expr):
        return True
    if depth >= _MAX_DEPTH:
        return False
    for node in ast.walk(expr):
        if isinstance(node, ast.Name) and node.id in names:
            if any(_mentions_entry(v, names, depth + 1, members) for v in names[node.id]):
                return True
        if (
            members
            and isinstance(node, ast.Attribute)
            and isinstance(node.value, ast.Name)
            and node.value.id == "self"
            and node.attr in members
        ):
            if any(_mentions_entry(v, names, depth + 1, members) for v in members[node.attr]):
                return True
    return False


def _is_create_issue(call: ast.Call) -> bool:
    func = call.func
    name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
    return name == "async_create_issue"


def problems(package: Path) -> list[str]:
    found: list[str] = []
    listed_seen: set[str] = set()
    for path in sorted(package.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        owner: dict[int, dict[str, list[ast.expr]]] = {}
        for cls in (n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)):
            members = _members(cls)
            for item in cls.body:
                owner[id(item)] = members
        for func in ast.walk(tree):
            if not isinstance(func, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            names = _assignments(func)
            members = owner.get(id(func))
            for node in ast.walk(func):
                if not (isinstance(node, ast.Call) and _is_create_issue(node)):
                    continue
                arg = _issue_id_arg(node)
                if arg is None:
                    continue
                key = f"{path.stem}.{func.name}"
                if key in NOT_PER_RECEIVER:
                    listed_seen.add(key)
                    continue
                if _mentions_entry(arg, names, members=members):
                    continue
                found.append(f"{path.name}:{node.lineno} {key}: {ast.unparse(arg)}")
    found.extend(
        f"NOT_PER_RECEIVER lists {key}, which raises no issue any more"
        for key in sorted(set(NOT_PER_RECEIVER) - listed_seen)
    )
    return found


def main() -> int:
    found = problems(PACKAGE)
    if not found:
        print("Every repair issue about a receiver carries its entry id.")
        return 0
    print("Repair issues whose id does not carry the receiver's entry id:\n")
    for line in found:
        print(f"  {line}")
    print(
        "\nWith two receivers such an issue is shared: one receiver's check clears"
        "\nor replaces the other's. Put the entry id into the id, or add the"
        "\nfunction to NOT_PER_RECEIVER with the reason it is about no single receiver."
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
