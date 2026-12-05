"""Tests for scripts/check_silent_excepts.py."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_the_package_has_none() -> None:
    assert _load("check_silent_excepts").main() == 0


def test_a_broad_except_that_only_passes_is_reported(tmp_path: Path) -> None:
    guard = _load("check_silent_excepts")
    (tmp_path / "keeper.py").write_text(
        "def f():\n    try:\n        g()\n    except Exception:\n        pass\n", encoding="utf-8"
    )
    (tmp_path / "fine.py").write_text(
        "def f():\n    try:\n        g()\n    except ValueError:\n        pass\n", encoding="utf-8"
    )
    assert guard.problems(tmp_path) == ["keeper.py: 1 silent broad except (lines 4), 0 allowed"]
