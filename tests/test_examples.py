"""The example card in examples/ and the code on docs/CARDS.md stay the same."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CARD = (ROOT / "examples" / "denonavr-example-card.js").read_text(encoding="utf-8")


def test_the_page_shows_the_code_of_the_card() -> None:
    page = (ROOT / "docs" / "CARDS.md").read_text(encoding="utf-8")
    snippet = re.search(r"```js\n(.*?)```", page, re.DOTALL)
    assert snippet is not None
    assert snippet.group(1).strip() in CARD


def test_the_card_looks_for_keys_that_are_pinned() -> None:
    pinned = json.loads((ROOT / "tests" / "fixtures" / "card_api.json").read_text(encoding="utf-8"))
    listed = re.search(r"const SWITCHES = (\[.*?\]);", CARD)
    assert listed is not None
    assert set(json.loads(listed.group(1))) <= set(pinned["translation_keys.switch"])
    for attribute in ("volume_db", "max_volume_db"):
        assert f"attributes.{attribute}" in CARD
        assert attribute in pinned["media_player_attributes"]
