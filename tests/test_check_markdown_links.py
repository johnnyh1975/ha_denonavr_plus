"""Tests for scripts/check_markdown_links.py."""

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


def test_absolute_links_to_this_repository_are_followed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    guard = _load("check_markdown_links")
    blob = f"https://github.com/{guard.REPO}/blob/main/"
    raw = f"https://raw.githubusercontent.com/{guard.REPO}/main/"
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "GUIDE.md").write_text("# Guide\n\n[back](../README.md#top)\n", encoding="utf-8")
    (tmp_path / "README.md").write_text(
        "# Top\n\n"
        f"[ok]({blob}docs/GUIDE.md#guide) [here](#top) [other](https://example.com/x.md)\n"
        f"[gone]({blob}docs/GONE.md) [heading]({blob}docs/GUIDE.md#gone)\n"
        f'<img src="{raw}docs/gone.png" alt="gone">\n'
        "[relative](docs/GUIDE.md)\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(guard, "ROOT", tmp_path)
    assert guard.main() == 1
    out = capsys.readouterr().out
    assert "4 link(s)" in out
    assert "does not exist: docs/GONE.md" in out
    assert "no heading matching '#gone'" in out
    assert "does not exist: docs/gone.png" in out
    assert "[relative](docs/GUIDE.md)' is relative" in out
