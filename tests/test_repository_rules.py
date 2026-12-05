"""Rules about the repository as a whole, from Roomba+ (each one a bug there).

Not tests of one module (AGENTS.md rule 2 is about those): each reads the
whole package or the whole test directory.
"""

from __future__ import annotations

import ast
import collections
import hashlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "custom_components" / "denonavr_plus"


def _sources() -> list[Path]:
    return sorted(PACKAGE.rglob("*.py"))


# ── A test defined twice never runs ──────────────────────────────────────


def test_no_module_level_name_in_the_tests_is_defined_twice() -> None:
    """Python keeps the later definition; pytest collects what is left, so
    the suite stays green while a test quietly leaves it (Roomba+ lost
    eight that way in one merge)."""

    offenders: dict[str, dict[str, int]] = {}
    for path in sorted((ROOT / "tests").glob("test_*.py")):
        counts = collections.Counter(
            node.name
            for node in ast.parse(path.read_text(encoding="utf-8")).body
            if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
        )
        if duplicated := {name: n for name, n in counts.items() if n > 1}:
            offenders[path.name] = duplicated
    assert offenders == {}


# ── A warning says what failed ───────────────────────────────────────────


def broad_warnings_without_cause(source: str, filename: str) -> list[str]:
    """Broad handlers that warn or log an error without the exception."""

    found: list[str] = []
    for handler in ast.walk(ast.parse(source)):
        if not isinstance(handler, ast.ExceptHandler):
            continue
        broad = handler.type is None or (isinstance(handler.type, ast.Name) and handler.type.id in ("Exception", "BaseException"))
        if not broad or handler.name is not None:
            continue
        body = ast.unparse(handler)
        if (".warning(" in body or ".error(" in body) and "exc_info" not in body and ".exception(" not in body:
            found.append(f"{filename}:{handler.lineno}")
    return found


def test_no_broad_warning_discards_the_exception() -> None:
    """A rate limit, a DNS failure and a refused login otherwise all read
    the same in a user's log."""

    found = [hit for path in _sources() for hit in broad_warnings_without_cause(path.read_text(encoding="utf-8"), path.name)]
    assert found == []


def test_the_warning_guard_can_fail() -> None:
    source = "try:\n    f()\nexcept Exception:\n    _LOGGER.warning('it failed')\n"
    assert broad_warnings_without_cause(source, "x.py") == ["x.py:3"]
    assert broad_warnings_without_cause(source.replace("Exception:", "Exception as err:"), "x.py") == []


# ── Every scheduled callable runs on the event loop ──────────────────────
#
# Home Assistant decides where to run a timer, event or dispatcher target
# from the callable itself: a coroutine function or a `@callback` runs on
# the event loop, anything else in the thread pool. In Roomba+ a plain
# function handed to async_track_time_interval ran the mission state
# machine on a worker thread, and entry.async_create_task from there
# raised "is not the running loop".

_SCHEDULERS = {
    # name: position of the callable among the positional arguments
    "async_track_time_interval": 1,
    "async_call_later": 2,
    "async_track_time_change": 1,
    "async_track_utc_time_change": 1,
    "async_track_point_in_time": 1,
    "async_track_point_in_utc_time": 1,
    "async_track_state_change_event": 2,
    "async_dispatcher_connect": 2,
    "async_listen": 1,
    "async_listen_once": 1,
}

# Targets the AST cannot follow. Each is checked at runtime instead, in
# the test named next to it.
_FOLLOWED_AT_RUNTIME: dict[str, str] = {}


def _on_the_loop(fn: ast.AST) -> bool:
    if isinstance(fn, ast.AsyncFunctionDef):
        return True
    return isinstance(fn, ast.FunctionDef) and any(
        (isinstance(d, ast.Name) and d.id == "callback")
        or (isinstance(d, ast.Attribute) and d.attr == "callback")
        for d in fn.decorator_list
    )


def _factory_on_the_loop(call: ast.Call, defs: dict[str, list[ast.AST]]) -> bool:
    """`self._waited(zone)`: a factory whose every return is a function of
    its own that runs on the loop."""

    func = call.func
    name = func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else None
    found = defs.get(name or "")
    if not found:
        return False
    for factory in found:
        inner = {
            node.name: node
            for node in ast.walk(factory)
            if node is not factory and isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        }
        returns = [node.value for node in ast.walk(factory) if isinstance(node, ast.Return) and node.value is not None]
        if not returns or not all(
            isinstance(value, ast.Name) and value.id in inner and _on_the_loop(inner[value.id]) for value in returns
        ):
            return False
    return True


def off_loop_targets(source: str, filename: str) -> list[str]:
    """Scheduler calls whose target would run in the thread pool."""
    tree = ast.parse(source, filename)
    defs: dict[str, list[ast.AST]] = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            defs.setdefault(node.name, []).append(node)
    problems: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", "")
        position = _SCHEDULERS.get(name)
        if position is None or len(node.args) <= position:
            continue
        target = node.args[position]
        where = f"{filename}:{node.lineno} {name}"
        if (
            isinstance(target, ast.Call)
            and isinstance(target.func, ast.Name)
            and target.func.id == "callback"
        ):
            continue
        if isinstance(target, ast.Call) and _factory_on_the_loop(target, defs):
            continue
        if isinstance(target, ast.Lambda):
            problems.append(f"{where}: a lambda runs in the thread pool")
            continue
        if isinstance(target, ast.Name) or (
            isinstance(target, ast.Attribute)
            and isinstance(target.value, ast.Name)
            and target.value.id == "self"
        ):
            target_name = target.id if isinstance(target, ast.Name) else target.attr
            found = defs.get(target_name)
            if found and all(_on_the_loop(d) for d in found):
                continue
            if found:
                problems.append(f"{where}: {target_name} is neither async nor @callback")
                continue
            # Not defined in this module (an HA method such as
            # async_write_ha_state): HA's own methods are callbacks.
            if target_name.startswith("async_"):
                continue
            problems.append(f"{where}: {target_name} cannot be followed")
            continue
        text = ast.unparse(target)
        if text not in _FOLLOWED_AT_RUNTIME:
            problems.append(f"{where}: {text} cannot be followed")
    return problems


def test_every_scheduled_target_runs_on_the_event_loop() -> None:
    problems: list[str] = []
    for path in _sources():
        problems += off_loop_targets(path.read_text(encoding="utf-8"), path.name)
    assert problems == []


@pytest.mark.parametrize(
    ("source", "found"),
    [
        ("def f(n): pass\nasync_track_time_interval(hass, f, t)", True),
        ("@callback\ndef f(n): pass\nasync_track_time_interval(hass, f, t)", False),
        ("async def f(n): pass\nasync_call_later(hass, 5, f)", False),
        ("async_track_time_interval(hass, lambda _: x(), t)", True),
        ("async_track_time_interval(hass, callback(lambda _: x()), t)", False),
        ("def g(): pass\nasync_dispatcher_connect(hass, SIG, g)", True),
        ("class A:\n def h(self, e): pass\n def s(self): self.hass.bus.async_listen('e', self.h)", True),
        ("async_dispatcher_connect(hass, SIG, self.async_write_ha_state)", False),
        ("def m(z):\n @callback\n def w(n): pass\n return w\nasync_call_later(hass, 5, m(1))", False),
        ("def m(z):\n def w(n): pass\n return w\nasync_call_later(hass, 5, m(1))", True),
    ],
)
def test_the_loop_guard_can_fail(source: str, found: bool) -> None:
    assert bool(off_loop_targets(source, "example.py")) is found


# ── No two large functions share a body ──────────────────────────────────

#: Hooks that rightly look alike across entity classes.
_ALIKE_BY_DESIGN = {"async_added_to_hass", "__init__", "available", "native_value"}


def test_no_two_large_functions_share_a_body() -> None:
    """Two copies drift: a fix lands in one. Compared by AST shape, so
    renamed copies are found too; small functions are left alone."""

    shapes: dict[str, list[str]] = {}
    for path in _sources():
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) or node.name in _ALIKE_BY_DESIGN:
                continue
            if (node.end_lineno or 0) - node.lineno < 12:
                continue
            body = [s for s in node.body if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))]
            key = hashlib.md5("".join(ast.dump(s, annotate_fields=False) for s in body).encode()).hexdigest()
            shapes.setdefault(key, []).append(f"{path.relative_to(PACKAGE)}::{node.name}")
    assert [names for names in shapes.values() if len(names) > 1] == []
