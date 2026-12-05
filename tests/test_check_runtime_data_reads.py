"""Tests for scripts/check_runtime_data_reads.py."""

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


def test_the_package_reads_only_what_the_coordinator_has() -> None:
    assert _load("check_runtime_data_reads").main() == 0


def test_a_name_the_coordinator_lacks_is_reported(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    guard = _load("check_runtime_data_reads")
    keeper = tmp_path / "keeper.py"
    keeper.write_text(
        "def f(entry):\n"
        "    coordinator = entry.runtime_data\n"
        "    return getattr(coordinator, \"device\", None), getattr(coordinator, \"last_message_ts\", None)\n",
        encoding="utf-8",
    )
    names = guard.declared()
    monkeypatch.setattr(guard, "PACKAGE", tmp_path)
    assert guard.phantom_reads(keeper, names) == ["  keeper.py:3 reads `last_message_ts`"]
