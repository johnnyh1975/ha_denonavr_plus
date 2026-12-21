#!/usr/bin/env python3
"""disclosure.yaml against the disclosure schema (version 1).

disclosure.yaml in the repository root lists what the integration connects
to (https://ha-barkley.github.io/disclosure/). The schema is kept in
.github/disclosure.schema.json, copied from the site (SHA-256
51c035784a6592333a1b2b911aa76aca6f6bf0c6b4cf91e44a7d33944b294cc3), so the
check does not depend on the site.

Needs jsonschema and PyYAML. The CI job installs both; where jsonschema is
missing (a local Home Assistant test environment), the check says so and
passes, and CI still runs it.

Exit 0 = valid (or skipped without jsonschema). Exit 1 = invalid, printed.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DISCLOSURE = ROOT / "disclosure.yaml"
SCHEMA = ROOT / ".github" / "disclosure.schema.json"


def main() -> int:
    try:
        import jsonschema
        import yaml
    except ImportError as err:
        print(f"disclosure.yaml not checked here: {err.name} is not installed (CI checks it).")
        return 0
    data = yaml.safe_load(DISCLOSURE.read_text(encoding="utf-8"))
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    errors = sorted(
        jsonschema.Draft202012Validator(schema).iter_errors(data), key=lambda e: list(e.path)
    )
    for error in errors:
        where = "/".join(str(part) for part in error.path) or "(top level)"
        print(f"disclosure.yaml {where}: {error.message}")
    if errors:
        return 1
    print("disclosure.yaml matches the disclosure schema.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
