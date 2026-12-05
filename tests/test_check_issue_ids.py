"""Tests for scripts/check_issue_ids.py."""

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


def test_every_issue_of_the_package_carries_its_entry_id() -> None:
    assert _load("check_issue_ids").main() == 0


def test_a_shared_issue_id_is_reported_and_a_member_that_builds_it_is_followed(tmp_path: Path) -> None:
    guard = _load("check_issue_ids")
    (tmp_path / "shared.py").write_text(
        "def f(hass):\n    ir.async_create_issue(hass, DOMAIN, \"one_for_all\")\n", encoding="utf-8"
    )
    (tmp_path / "member.py").write_text(
        "class C:\n"
        "    @property\n"
        "    def _issue_id(self):\n"
        "        return f\"x_{self.config_entry.entry_id}\"\n"
        "    def f(self):\n"
        "        ir.async_create_issue(self.hass, DOMAIN, self._issue_id)\n",
        encoding="utf-8",
    )
    found = guard.problems(tmp_path)
    assert len(found) == 1 and found[0].startswith("shared.py:2")
