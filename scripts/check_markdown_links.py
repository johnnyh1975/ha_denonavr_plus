#!/usr/bin/env python3
"""Markdown link checker for README.md + docs/*.md, for links into this repository.

Ported from Roomba+ (johnnyh1975/ha_roomba_plus). Incidents and version
numbers mentioned below happened there.

Checks relative links (../README.md, FEATURES.md, FEATURES.md#anchor) and
absolute links to this repository's own files on main
(https://github.com/<repo>/blob/main/... and the raw.githubusercontent.com
form), also in src="..." of an <img> — the ones that can break from an edit
in this repo. Other external links are out of scope: checking those needs a
network call per link and belongs to a tool like lychee if ever wanted, not
this script.

README.md itself has only absolute links (and #anchors within it): the
Marketplace and HACS show it outside GitHub, where a relative link leads
nowhere.

Verifies two things per link:
  1. The target file exists (relative to the linking file's own
     directory).
  2. If the link has a #fragment, that fragment matches an actual heading
     in the target file, using a reimplementation of GitHub's heading-
     anchor rules (lowercase, strip most punctuation, each space -> one
     hyphen, un-collapsed).

Verified against github-slugger 2.0.0, the widely-used reverse-engineering
of GitHub's own unpublished anchor algorithm, rather than against a guess.
slugify() below matches it for every heading in this repo. Two cases were
checked explicitly because an earlier version of this docstring called
them unreliable:

  * EM-DASH headings round-trip correctly. "Path A — XVMC v2.4.1+" gives
    "path-a--xvmc-v241" in both. The seven links that touch such headings
    (docs/FEATURES.md, docs/TROUBLESHOOTING.md,
    docs/xiaomi-vacuum-map-card.md) were never wrong.

  * EMOJI-PREFIXED headings do NOT. GitHub strips the emoji but keeps the
    space it leaves behind, so "## 🔌 Setup" anchors as "#-setup" with a
    leading hyphen -- and a variation selector (U+FE0F, as in 🗺️)
    survives the strip entirely, producing an anchor with an invisible
    leading character. Six COMPARISON.md headings carried emoji and their
    links were broken on the rendered page. The emoji were removed from
    those headings rather than the links being written around the
    artefact; the other headings in that file never had any, so it is
    also more consistent now.

The remaining unverified corner is a heading whose emoji is not at the
start. Nothing in this repo has one. If one is added and this script
flags it, check the rendered page before changing anything -- and change
the heading, not this script.

Exit 0 = no problems found. Exit 1 = at least one problem (see output).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LINK_PATTERN = re.compile(r"\[([^\]]*)\]\(([^)\s]+)\)")
IMAGE_PATTERN = re.compile(r'<(img|source)\b[^>]*?\bsrc(?:set)?="([^"\s]+)"')
REPO = "johnnyh1975/ha_denonavr_plus"
OWN_LINK = re.compile(
    rf"https://(?:github\.com/{REPO}/(?:blob|tree)|raw\.githubusercontent\.com/{REPO})/main/(.+)"
)
HEADING_PATTERN = re.compile(r"^#{1,6}\s+(.*)$", re.MULTILINE)


def slugify(heading: str) -> str:
    # Mirrors github-slugger (the reverse-engineering of GitHub's own,
    # unpublished algorithm) exactly: lowercase, drop the punctuation/
    # symbol classes, then every remaining space becomes one hyphen.
    #
    # DO NOT re-trim after the substitution. An emoji-prefixed heading
    # like "## 🔌 Setup & Prerequisites" leaves a LEADING SPACE once the
    # emoji is gone, and GitHub turns that into a LEADING HYPHEN:
    # "-setup--prerequisites". A trim here produces
    # "setup--prerequisites" and is wrong.
    #
    # That trim was in this script, and it cost real links. Six
    # COMPARISON.md anchors had been rewritten to match it and were
    # broken on the rendered page for as long as the trim made this
    # script agree with them. Verified against github-slugger 2.0.0
    # rather than by guessing a second time. The emoji have since been
    # removed from those headings, so no anchor in this repo depends on
    # the leading-hyphen case any more -- but the rule stands for the
    # next one added.
    heading = heading.strip().lower()
    heading = re.sub(r"[^\w\s-]", "", heading)
    heading = re.sub(r" ", "-", heading)
    return heading


def heading_slugs(path: Path) -> set[str]:
    text = path.read_text(encoding="utf-8")
    # GitHub numbers a repeated heading: demand-cleaning, demand-cleaning-1.
    slugs: set[str] = set()
    counts: dict[str, int] = {}
    for heading in HEADING_PATTERN.findall(text):
        slug = slugify(heading)
        slugs.add(slug if slug not in counts else f"{slug}-{counts[slug]}")
        counts[slug] = counts.get(slug, 0) + 1
    # An explicit anchor, kept where a section moved away:
    # <a id="old-section"></a>. GitHub keeps it (as user-content-...,
    # which its links resolve).
    slugs |= set(re.findall(r'<a (?:id|name)="([^"]+)"', text))
    return slugs


def files_to_check() -> list[Path]:
    files = [ROOT / "README.md"]
    docs_dir = ROOT / "docs"
    if docs_dir.exists():
        # Every page, also in the folders (reference/, guides/, ...);
        # the care guides have their own check (check_care_guides).
        files.extend(sorted(
            p for p in docs_dir.rglob("*.md") if p.relative_to(docs_dir).parts[0] != "care"
        ))
    return files


def main() -> int:
    problems: list[str] = []

    for md_file in files_to_check():
        text = md_file.read_text(encoding="utf-8")
        for match in (*LINK_PATTERN.finditer(text), *IMAGE_PATTERN.finditer(text)):
            link_text, target = match.groups()

            if own := OWN_LINK.fullmatch(target):
                base, path = ROOT, own[1]
            elif target.startswith(("http://", "https://", "mailto:")):
                continue
            else:
                base, path = md_file.parent, target
                if md_file == ROOT / "README.md" and not target.startswith("#"):
                    problems.append(
                        f"README.md: link '[{link_text}]({target})' is relative; "
                        "the Marketplace shows the README outside GitHub, so make it absolute"
                    )

            file_part, _, fragment = path.partition("#")

            if file_part:
                resolved = (base / file_part).resolve()
                if not resolved.exists():
                    problems.append(
                        f"{md_file.relative_to(ROOT)}: link '[{link_text}]({target})' "
                        f"-> target file does not exist: {file_part}"
                    )
                    continue
            else:
                resolved = md_file

            if fragment and resolved.suffix == ".md":
                slugs = heading_slugs(resolved)
                if slugify(fragment) not in slugs:
                    problems.append(
                        f"{md_file.relative_to(ROOT)}: link '[{link_text}]({target})' "
                        f"-> no heading matching '#{fragment}' in {resolved.relative_to(ROOT)} "
                        f"(check the rendered page before editing either side — see docstring)"
                    )

    if problems:
        print(f"::error::{len(problems)} link(s) needing attention:")
        for p in problems:
            print(f"    {p}")
        return 1

    print("OK: all markdown links into this repository resolve.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
