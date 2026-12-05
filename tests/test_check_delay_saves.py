"""Tests for scripts/check_delay_saves.py."""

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


def test_the_package_flushes_every_delayed_save() -> None:
    assert _load("check_delay_saves").main() == 0


def test_a_delayed_save_without_a_flush_is_reported(tmp_path: Path) -> None:
    guard = _load("check_delay_saves")
    (tmp_path / "keeper.py").write_text(
        "class Keeper:\n    def note(self):\n        self._store.async_delay_save(self._data, 5)\n",
        encoding="utf-8",
    )
    assert len(guard.problems(tmp_path)) == 1
