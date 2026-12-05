"""Tests for scripts/mutation_probe.py: it runs outside CI, this keeps it from rotting."""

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


def test_every_mutation_finds_its_source_once() -> None:
    probe = _load("mutation_probe")
    assert {m.key: probe.applies(m) for m in probe.MUTATIONS if probe.applies(m) != 1} == {}


def test_every_mutation_names_test_files_that_exist() -> None:
    probe = _load("mutation_probe")
    assert [(m.key, t) for m in probe.MUTATIONS for t in m.tests if not (probe.ROOT / t).is_file()] == []


def test_keys_are_unique() -> None:
    probe = _load("mutation_probe")
    keys = [m.key for m in probe.MUTATIONS]
    assert len(keys) == len(set(keys))
