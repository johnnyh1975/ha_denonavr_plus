#!/usr/bin/env python3
"""The comparison chart shows the marks of the tables it stands above.

docs/DENON_AVR_OR_HEOS.md has a chart (docs/images/comparison-light.svg and
-dark.svg) of the marks in its folded tables: ✓ yes, ◐ partly, – no. The
chart is drawn from the tables, so a changed table needs a new chart:

    python3 scripts/check_comparison_chart.py --write

Without --write it only compares. Exit 0: up to date. Exit 1: a chart is
out of date or missing, or a cell has no mark.
"""

from __future__ import annotations

import argparse
import re
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = Path("docs/DENON_AVR_OR_HEOS.md")
IMAGES = Path("docs/images")

THEMES = {
    "light": {"text": "#1f2328", "line": "#d1d9e0", "yes": "#0969da", "no": "#59636e"},
    "dark": {"text": "#f0f6fc", "line": "#3d444d", "yes": "#4493f8", "no": "#9198a1"},
}
MARKS = ("✓", "◐", "–")
_TABLE = re.compile(r"<summary><b>(.+?)</b></summary>\n\n(.+?)\n\n</details>", re.DOTALL)

WIDTH, COLUMN, FIRST_COLUMN, ROW, TOP = 600, 85, 385, 26, 44

type Topic = tuple[str, list[tuple[str, list[str]]]]


def read(page: str) -> tuple[list[str], list[Topic]]:
    """(the compared integrations, per topic its rows with their marks)."""

    columns: list[str] = []
    topics: list[Topic] = []
    for title, table in _TABLE.findall(page):
        lines = [
            [cell.strip() for cell in line.strip().strip("|").split("|")]
            for line in table.splitlines()
        ]
        # The first header cell is empty: strip("|") leaves its blank.
        columns = lines[0][1:]
        rows = []
        for name, *cells in lines[2:]:
            marks = [cell[:1] for cell in cells]
            if len(marks) != len(columns) or any(mark not in MARKS for mark in marks):
                raise ValueError(f"{title}, {name}: each cell starts with one of {' '.join(MARKS)}")
            rows.append((name, marks))
        topics.append((title, rows))
    if not topics:
        raise ValueError(f"no tables found in {PAGE}")
    return columns, topics


def draw(columns: list[str], topics: list[Topic], colors: dict[str, str]) -> str:
    """The chart as SVG."""

    out: list[str] = []
    centers = [FIRST_COLUMN + COLUMN * index for index in range(len(columns))]
    for center, column in zip(centers, columns, strict=True):
        words = column.split()
        # Two lines at most: "Denon AVR" / "Plus".
        lines = [" ".join(words[:2]), " ".join(words[2:])]
        for offset, line in enumerate(filter(None, lines)):
            out.append(
                f'<text x="{center}" y="{18 + 16 * offset}" text-anchor="middle" '
                f'font-weight="600">{escape(line)}</text>'
            )
    y = TOP
    for title, rows in topics:
        y += 30
        out.append(f'<text x="8" y="{y}" font-weight="600">{escape(title)}</text>')
        y += 10
        for name, marks in rows:
            out.append(f'<path d="M8 {y}H{WIDTH - 8}" stroke="{colors["line"]}"/>')
            middle = y + ROW // 2
            out.append(f'<text x="8" y="{middle + 5}">{escape(name)}</text>')
            for center, mark in zip(centers, marks, strict=True):
                out.append(_mark(mark, center, middle, colors))
            y += ROW
    height = y + 10
    body = "\n".join(out)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" '
        f'viewBox="0 0 {WIDTH} {height}" font-size="13" fill="{colors["text"]}" '
        'font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Noto Sans,Helvetica,Arial,sans-serif">\n'
        f"{body}\n</svg>\n"
    )


def _mark(mark: str, x: int, y: int, colors: dict[str, str]) -> str:
    if mark == "✓":
        return f'<circle cx="{x}" cy="{y}" r="7" fill="{colors["yes"]}"/>'
    if mark == "◐":
        return (
            f'<circle cx="{x}" cy="{y}" r="6.25" fill="none" stroke="{colors["yes"]}" '
            f'stroke-width="1.5"/><path d="M{x} {y - 6}a6 6 0 0 0 0 12z" fill="{colors["yes"]}"/>'
        )
    return f'<path d="M{x - 4} {y}h8" stroke="{colors["no"]}" stroke-width="1.5"/>'


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare or draw the comparison chart.")
    parser.add_argument("--write", action="store_true", help="draw the charts anew")
    write = parser.parse_args(argv).write

    try:
        columns, topics = read((ROOT / PAGE).read_text(encoding="utf-8"))
    except ValueError as err:
        print(f"::error::{err}")
        return 1
    stale = []
    for theme, colors in THEMES.items():
        path = ROOT / IMAGES / f"comparison-{theme}.svg"
        svg = draw(columns, topics, colors)
        if write:
            path.write_text(svg, encoding="utf-8")
        elif not path.exists() or path.read_text(encoding="utf-8") != svg:
            stale.append(path.name)
    if stale:
        print(
            f"::error::{', '.join(stale)} does not match the tables in {PAGE}. "
            "Run: python3 scripts/check_comparison_chart.py --write"
        )
        return 1
    print("OK: the comparison chart matches its tables.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
