"""Tests for scripts/check_comparison_chart.py."""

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


PAGE = """<details>
<summary><b>Zones & rooms</b></summary>

| | Denon AVR | Denon AVR Plus |
|---|---|---|
| Zones | ◐ a player each | ✓ |

</details>
"""


def test_a_changed_table_needs_a_new_chart(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    guard = _load("check_comparison_chart")
    monkeypatch.setattr(guard, "ROOT", tmp_path)
    page = tmp_path / guard.PAGE
    (tmp_path / guard.IMAGES).mkdir(parents=True)
    page.write_text(PAGE, encoding="utf-8")

    assert guard.main([]) == 1
    assert guard.main(["--write"]) == 0
    assert guard.main([]) == 0
    assert "Zones &amp; rooms" in (tmp_path / guard.IMAGES / "comparison-light.svg").read_text("utf-8")

    page.write_text(PAGE.replace("| ✓ |", "| – |"), encoding="utf-8")
    assert guard.main([]) == 1
    page.write_text(PAGE.replace("| ✓ |", "| yes |"), encoding="utf-8")
    capsys.readouterr()
    assert guard.main([]) == 1
    assert "Zones & rooms, Zones: each cell starts with" in capsys.readouterr().out
