"""Names in the documentation must exist in the code.

WHY (from Roomba+). A review of its docs found about twenty names that
did not exist: actions never registered, entity ids never created, menu
paths to options that had moved. The link check only follows links; a
user copies these names into an automation or looks for them in the
Configure dialog.

WHAT IT CHECKS, in README.md and docs/*.md (not docs/UPGRADING.md, which
records names as they were):

- actions, `denonavr_plus.<name>`: in services.yaml, or a module or
  subpackage of the integration (logger names such as
  `custom_components.denonavr_plus.avr`), or a file name;
- events, `denonavr_plus_<name>`: a string the code uses;
- menu paths, `Configure > <entry>[ > <step>]` (or with `→`): the entry is one of the
  options menu, and each further step is a menu entry or a field label of
  the options (strings.json).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CC = ROOT / "custom_components" / "denonavr_plus"
DOMAIN = "denonavr_plus"
SKIP = {"UPGRADING.md"}
FILE_SUFFIXES = {"zip", "yaml", "json", "py", "md", "png", "log"}

_ACTION = re.compile(rf"\b{DOMAIN}\.([a-z_]+)")
_EVENT = re.compile(rf"\b{DOMAIN}_([a-z_]+)")
_MENU = re.compile(r"Configure (?:→|>) ([^*|`\n]+)")


def _labels(strings: dict) -> tuple[set[str], set[str]]:
    """(the options menu's entries, every label and menu entry of the options)."""

    steps = strings["options"]["step"]
    menu = set(steps["init"]["menu_options"].values())
    labels: set[str] = set()

    def walk(node: object) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                if key in ("data", "menu_options", "sections") and isinstance(value, dict):
                    for item in value.values():
                        if isinstance(item, str):
                            labels.add(item)
                        elif isinstance(item, dict) and isinstance(item.get("name"), str):
                            labels.add(item["name"])
                if key == "title" and isinstance(value, str):
                    labels.add(value)
                walk(value)

    walk(steps)
    return menu, labels | menu


def _step_found(step: str, labels: set[str]) -> bool:
    """A step names a label when a label starts with it (the docs may shorten)."""

    step = step.strip().rstrip(".:,;")
    return any(label == step or label.startswith(step) for label in labels)


def problems() -> list[str]:
    actions = set(yaml.safe_load((CC / "services.yaml").read_text(encoding="utf-8")))
    modules = {path.stem for path in CC.glob("*.py")} | {path.name for path in CC.iterdir() if path.is_dir()}
    code = "\n".join(path.read_text(encoding="utf-8") for path in CC.rglob("*.py"))
    menu, labels = _labels(json.loads((CC / "strings.json").read_text(encoding="utf-8")))
    found: list[str] = []
    pages = [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]
    for page in pages:
        if page.name in SKIP:
            continue
        for number, line in enumerate(page.read_text(encoding="utf-8").splitlines(), 1):
            where = f"{page.relative_to(ROOT)}:{number}"
            for name in _ACTION.findall(line):
                if name not in actions and name not in modules and name not in FILE_SUFFIXES:
                    found.append(f"{where}: action {DOMAIN}.{name} does not exist")
            for name in _EVENT.findall(line):
                if f"{DOMAIN}_{name}" not in code and f'_{name}"' not in code:
                    found.append(f"{where}: event {DOMAIN}_{name} is not one the code uses")
            for path in _MENU.findall(line):
                steps = [step for step in re.split(r"\s*(?:→|>)\s*", path) if step.strip()]
                if not steps:
                    continue
                first = steps[0].strip().rstrip(".:,;")
                first = re.split(r"[.:,;(]", first)[0].strip()
                if not any(entry == first or first.startswith(entry) for entry in menu):
                    found.append(f"{where}: Configure → {first}: no such entry in the options menu")
                    continue
                for step in steps[1:]:
                    step = re.split(r"[.:,;(]", step)[0].strip()
                    if step and not _step_found(step, labels):
                        found.append(f"{where}: Configure → … → {step}: no such option")
    return found


def main() -> int:
    found = problems()
    if not found:
        print("OK: actions, events and menu paths in the docs exist.")
        return 0
    print("Names in the docs that the code does not have:\n")
    for line in found:
        print(f"  {line}")
    print("\nCorrect the name in the docs, or the code if the docs are right.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
