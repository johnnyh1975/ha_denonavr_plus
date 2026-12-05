"""Attributes read off the coordinator by name must be attributes it has.

WHY (from Roomba+, where it shipped). A check read
`getattr(coordinator, "last_message_ts", None)`, an attribute the
coordinator did not have, got None every time and carried on: the feature
was inert in the release that added it. Strict typing does not help here,
because `getattr` with a name in a string is not checked.

WHAT IT CHECKS. Every `getattr(x, "name", ...)` whose object is visibly
the runtime data -- a name or attribute called `runtime_data` or
`coordinator` -- must name something `DenonAvrCoordinator` has: an
attribute it sets on `self`, a class attribute, a method or a property,
also from its base classes in this package and Home Assistant's
`DataUpdateCoordinator` (read from the installed Home Assistant when it is
there). A read that is deliberate goes on `_ALLOWED` with the reason.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "custom_components" / "denonavr_plus"

#: Names that are visibly the runtime data.
_RUNTIME_ALIASES = {"runtime_data", "coordinator", "_coordinator"}

#: "module.py:name" read deliberately though the coordinator lacks it.
_ALLOWED: dict[str, str] = {}

#: What DataUpdateCoordinator gives every coordinator, when Home Assistant
#: is not installed to read it from.
_BASE_FALLBACK = {
    "hass",
    "config_entry",
    "data",
    "last_update_success",
    "last_exception",
    "logger",
    "name",
    "update_interval",
    "async_add_listener",
    "async_update_listeners",
    "async_request_refresh",
    "async_refresh",
    "async_set_updated_data",
    "async_config_entry_first_refresh",
}


def _class_members(cls: ast.ClassDef) -> set[str]:
    found: set[str] = set()
    for item in cls.body:
        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
            found.add(item.name)
        elif isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
            found.add(item.target.id)
        elif isinstance(item, ast.Assign):
            found.update(t.id for t in item.targets if isinstance(t, ast.Name))
    for node in ast.walk(cls):
        targets: list[ast.expr] = []
        if isinstance(node, ast.Assign):
            targets = list(node.targets)
        elif isinstance(node, ast.AnnAssign):
            targets = [node.target]
        for target in targets:
            if isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name) and target.value.id == "self":
                found.add(target.attr)
    return found


def declared() -> set[str]:
    """Everything the coordinator has, by name."""

    tree = ast.parse((PACKAGE / "coordinator.py").read_text(encoding="utf-8"))
    classes = {node.name: node for node in ast.walk(tree) if isinstance(node, ast.ClassDef)}
    names: set[str] = set()
    todo = ["DenonAvrCoordinator"]
    while todo:
        cls = classes.get(todo.pop())
        if cls is None:
            continue
        names |= _class_members(cls)
        for base in cls.bases:
            base_name = base.value.id if isinstance(base, ast.Subscript) and isinstance(base.value, ast.Name) else getattr(base, "id", None)
            if base_name in classes:
                todo.append(base_name)
    try:
        from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
    except ImportError:
        names |= _BASE_FALLBACK
    else:
        names |= set(dir(DataUpdateCoordinator))
        probe = ast.parse(Path(sys.modules[DataUpdateCoordinator.__module__].__file__ or "").read_text(encoding="utf-8"))
        for node in ast.walk(probe):
            if isinstance(node, ast.ClassDef) and node.name == "DataUpdateCoordinator":
                names |= _class_members(node)
    return names


def phantom_reads(path: Path, names: set[str]) -> list[str]:
    found: list[str] = []
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if not (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "getattr"
            and len(node.args) >= 2
            and isinstance(node.args[1], ast.Constant)
            and isinstance(node.args[1].value, str)
        ):
            continue
        target, name = node.args[0], node.args[1].value
        base = target.id if isinstance(target, ast.Name) else target.attr if isinstance(target, ast.Attribute) else None
        if base not in _RUNTIME_ALIASES:
            continue
        if name in names or f"{path.name}:{name}" in _ALLOWED:
            continue
        found.append(f"  {path.relative_to(PACKAGE)}:{node.lineno} reads `{name}`")
    return found


def main() -> int:
    names = declared()
    problems: list[str] = []
    for path in sorted(PACKAGE.rglob("*.py")):
        problems.extend(phantom_reads(path, names))
    if problems:
        print("Attributes read off the coordinator by name that it does not have:")
        print("\n".join(sorted(set(problems))))
        print(
            "\n`getattr(coordinator, 'phantom', None)` returns None and the code"
            "\ncarries on, so the feature does nothing. Read an attribute the"
            "\ncoordinator has, or add the read to _ALLOWED with the reason."
        )
        return 1
    print(f"OK: reads off the coordinator checked against {len(names)} names.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
