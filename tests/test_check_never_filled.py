"""Tests for scripts/check_never_filled.py."""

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


def test_the_package_fills_what_it_creates_empty() -> None:
    assert _load("check_never_filled").main() == 0


def test_a_container_never_filled_is_reported(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    guard = _load("check_never_filled")
    (tmp_path / "keeper.py").write_text(
        "class Keeper:\n"
        "    def __init__(self):\n"
        "        self._dead = {}\n"
        "        self._used = {}\n"
        "    def read(self):\n"
        "        return len(self._dead)\n"
        "def fill(keeper):\n"
        "    keeper._used[1] = 2\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(guard, "PACKAGE", tmp_path)
    assert guard.main() == 1
    (tmp_path / "keeper.py").write_text(
        (tmp_path / "keeper.py").read_text(encoding="utf-8") + "    keeper._dead.update(x=1)\n", encoding="utf-8"
    )
    assert guard.main() == 0
