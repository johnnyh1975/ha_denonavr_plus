# Working on Denon AVR Plus

For people and coding agents alike. Denon AVR Plus is a Home Assistant
custom integration for Denon and Marantz AV receivers. It talks to the
receiver locally: telnet (port 23) for state and control with push updates,
HTTP (port 8080, 80 on older ones) for discovery, the setup API (HTTPS
10443 or HTTP 11080) for settings without a telnet command, HEOS (port 1255)
for now playing, and UPnP (port 60006) for the firmware version.

This page has the rules. How the parts fit together, with a diagram, and
where a change belongs is in `ARCHITECTURE.md`; how to contribute and test a
receiver is in `CONTRIBUTING.md`. The rule itself is written here; the
other two may sum it up.

## Layout

| What | Where |
|---|---|
| The architecture: layers, the way of a value, decisions | `ARCHITECTURE.md` |
| The integration | `custom_components/denonavr_plus/` |
| The receiver client, without Home Assistant | `custom_components/denonavr_plus/avr/` |
| The protocol grammar (command tokens, values) | `custom_components/denonavr_plus/avr/protocol_profile.json`, its schema in `avr/profile_schema.py` |
| Its texts (English source) | `custom_components/denonavr_plus/strings.json` |
| Translations | `custom_components/denonavr_plus/translations/` |
| Tests | `tests/test_<module>.py`, `tests/test_avr_<module>.py` for `avr/` |
| The example dashboard and the example card of the docs | `examples/` |
| Recorded receiver data for tests | `tests/fixtures/` |
| Repository checks | `scripts/check_*.py` |
| Fixed defects put back, to see whether a test notices | `scripts/mutation_probe.py` |
| Tests that assert on unconfirmed protocol facts | `scripts/list_assumed_tests.py` |
| Read-only probe of a receiver's capabilities | `tools/probe_receiver.py` |
| The pictures of the docs, taken by script | `tools/screenshots/take.mjs`, with the simulated receiver of `tools/simulate_receiver.py` |
| Release notes, one file per version | `release-notes/` |
| User guide, step by step with screenshots | `docs/USER_GUIDE.md` |
| Everything to look up, one topic per page | `docs/OPTIONS.md`, `ENTITIES.md`, `ACTIONS.md`, `AUTOMATIONS.md`, `VOICE.md`, `MUSIC_ASSISTANT.md`, `LIMITATIONS.md`, `HOW_IT_WORKS.md`, `REMOVING.md` |
| Signpost to them that keeps the old anchors | `docs/REFERENCE.md` |
| Problems, one heading per symptom with **Description** and **Resolution** | `docs/TROUBLESHOOTING.md` |
| Which integration fits, the built-in ones or this one, with every difference | `docs/DENON_AVR_OR_HEOS.md`, its chart drawn by `scripts/check_comparison_chart.py --write` |
| Switching from the official integration | `docs/MIGRATING.md` |
| How to contribute and test a receiver | `CONTRIBUTING.md` |
| Upgrade notes | `docs/UPGRADING.md` |
| How to report a vulnerability, what the integration talks to | `SECURITY.md` |
| What the integration connects to, machine-readable (checked against `.github/disclosure.schema.json`) | `disclosure.yaml` |

## Before you open a pull request

```bash
bash scripts/check_all.sh
```

It runs every check the CI runs: the repository checks, ruff, strict mypy
against its baseline, the test suite and the coverage per module. CI then
repeats the tests on two Home Assistant versions, the supported minimum
(2026.8) and a current one, both on Python 3.14; code has to work on both.

Coverage: 95 % per module is the rule. Modules that are not there yet are
held at a floor in `scripts/coverage_floors.json` that may only go up. New
modules start at 95 %.

## Rules

1. **Every fix comes with a test that fails without it.** Run the test
   with the fix reverted and say in the pull request that it failed.
   Keep tests to the core of the change. What a value from the receiver
   means is expected as the receiver (a recording, a report) or its
   documentation says; everything else as it is meant to behave. An
   expectation copied from a run of the code only proves that the code does
   what it does. The entity snapshot of rule 11 is such a copy on purpose:
   it guards against unintended change.
   A fix of a defect found in a review also adds the defect to
   `scripts/mutation_probe.py`, which puts each one back and runs the tests
   near it; run it before a minor version (it is not part of the CI: a
   survivor is a question, not a red build).
2. **One test file per module**: tests for `config_flow.py` go in
   `tests/test_config_flow.py`, tests for `avr/parser.py` in
   `tests/test_avr_parser.py`.
3. **Build objects through their constructors in tests.** Setting private
   attributes by hand on an object made without `__init__` hides missing
   attributes.
4. **A background task catches what it can expect**, such as an
   unreachable receiver. Otherwise the error surfaces only as "Task
   exception was never retrieved".
5. **No private data**, not in code, tests, fixtures or docs. Use
   placeholders: `192.0.2.x` for addresses, `aa:bb:cc:dd:ee:ff` for MACs,
   `user@example.com` for accounts. Recorded receiver data is anonymised
   before it is committed. The CI checks every added line
   (`scripts/check_private_data.py`).
6. **Diagnostics contain no address, MAC or serial number.**
7. **Texts go in `strings.json` and every translation** (de, en, es, fr,
   it, nl, pl, pt). Keys are `[a-z0-9-_]`, and do not start or end with
   `-` or `_`; Home Assistant rejects anything else
   (`scripts/check_translations.py`). Entity ids are built from the English
   name in every language (`entity.py`, `suggested_object_id`), so name
   entities through `translation_key`, with placeholders for parts that
   come from the receiver, and keep device names English. The locale-slug
   guard enforces this (`scripts/check_locale_slugs.py`).
8. **Protocol facts say where they come from.** A command token or value
   that has not been confirmed on a receiver is marked in its test with
   `@pytest.mark.assumed("what is unconfirmed, and what would settle it")`.
   No texts or images copied from Denon or Marantz apps or manuals.
9. **Docs say how things are now.** History goes in the release notes,
   what a user must do in `docs/UPGRADING.md`. The README is a front page of
   about 850 words, with absolute links only, because the Marketplace shows
   it outside GitHub; details go in `docs/`.
10. **Leave versions to the maintainer.** No version bump in
    `manifest.json`, no new release-notes file; describe the change in the
    pull request and it is written up at release.
11. **A change to what users have installed comes with a migration.**
    Entry data, options, unique ids and device identifiers are versioned
    (`CONFIG_VERSION`, `CONFIG_MINOR_VERSION` in `const.py`). Change one of
    them only together with a step in `migrations.py` and its test in
    `tests/test_migrations.py`. Entity ids, start states and categories of
    a recorded receiver are pinned in
    `tests/fixtures/entity_ids/AVC-X3700H.json`; update it on purpose
    (`UPDATE_ENTITY_SNAPSHOT=1 pytest tests/test_entity.py`) and say in the
    pull request what changed for users. Names that dashboard cards of
    others use (`docs/CARDS.md`) are pinned in `tests/fixtures/card_api.json`:
    adding is fine, removing or renaming needs an announcement first.
12. **Zero, missing and unknown are three things.** `None` means that the
    receiver has not reported it. Ask `is None`, not `if value:` or
    `value or 0`, where 0, False or an empty text can be a real value.
    Unknown is shown as unknown. The exception today are the switches:
    they show off until the receiver reports (`switch.py`, pinned in
    `tests/test_switch.py`).
13. **One rule, one place.** What a value from the receiver means is decoded
    in one function, used by telnet and HTTP alike. If the second place
    needs the rule, it calls the first.
14. **Tests go the whole way.** A test of a feature feeds the recorded line
    or page (`tests/fixtures/`) and asserts on the entity's state, not on a
    dict made up in between. A test of `avr/` starts at the same line or page
    and ends at the decoded value, or at the command sent. Logic of Home
    Assistant alone (options, migrations, timers) starts at its own input.
    Where no recording exists, say so (rule 8). A test that searches the source text guards a rule of the
    repository; it never proves that a feature works.
15. **Never restructure and fix in the same pull request.** A move of code
    changes no behaviour, and a fix is small enough to read.
16. **Comments say why the code is as it is today.** No numbers of internal
    plans and no files that are not in this repository. What is known about
    receivers goes in `docs/protocol/`, history in Git. Older comments are
    put right when their code is changed anyway.
17. **Large modules take on no new topics.** A new topic gets a module of its own
    (`ARCHITECTURE.md`, "Size"). Do not split one only because it is long.
18. **Nothing goes to `main` directly**, no release commit, notes or docs
    either: a branch, a pull request, a squash merge.
19. **Short in the dialog, complete in the docs.** The description of a field
    says what it does in one sentence, up to about 15 words in English. What
    would surprise the user stays, such as "pauses other linked players".
    The details go on the field's page in `docs/`. Longer descriptions from
    before are shortened when they are changed anyway.
20. **A message says first what to do, then why.** A repair, an error, or a
    finding of *Why no sound?* and *Picture check* names the next step, unless
    it has fixed the cause itself.
21. **What overwrites settings asks first and can be undone.** A function that
    changes several settings of the receiver, or moves entities, says before it
    starts what changes. It offers a way back, or says that there is none.
22. **Show a new or changed dialog before it is merged**: pictures in the pull
    request at phone width, light and dark, with example data.

## Pull requests

Say which receiver you tested on (model, firmware) and whether a coding
assistant helped. Both are fine; the maintainer reviews and tests either
way.
