"""Tests for scripts/check_doc_names.py."""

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


def test_the_docs_name_what_exists() -> None:
    assert _load("check_doc_names").main() == 0


def test_a_name_or_menu_path_that_does_not_exist_is_reported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import shutil

    guard = _load("check_doc_names")
    shutil.copytree(ROOT / "custom_components", tmp_path / "custom_components")
    (tmp_path / "docs").mkdir()
    (tmp_path / "README.md").write_text(
        "Call `denonavr_plus.duck`, not `denonavr_plus.reset_volume`.\n"
        "**Configure → Volume → Remember the volume per input**, **Configure → Lighting**.\n"
        "**Configure > Volume**, **Configure > Heating**.\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(guard, "ROOT", tmp_path)
    monkeypatch.setattr(guard, "CC", tmp_path / "custom_components" / "denonavr_plus")
    found = guard.problems()
    assert [line.split(": ", 1)[1] for line in found] == [
        "action denonavr_plus.reset_volume does not exist",
        "Configure → Lighting: no such entry in the options menu",
        "Configure → Heating: no such entry in the options menu",
    ]
