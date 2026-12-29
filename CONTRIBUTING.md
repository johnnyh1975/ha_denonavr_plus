# Contributing to Denon AVR Plus

[![Hassfest](https://github.com/johnnyh1975/ha_denonavr_plus/actions/workflows/hassfest.yml/badge.svg)](https://github.com/johnnyh1975/ha_denonavr_plus/actions/workflows/hassfest.yml)
[![HACS Validation](https://github.com/johnnyh1975/ha_denonavr_plus/actions/workflows/hacs.yml/badge.svg)](https://github.com/johnnyh1975/ha_denonavr_plus/actions/workflows/hacs.yml)
[![Typing](https://github.com/johnnyh1975/ha_denonavr_plus/actions/workflows/typing.yml/badge.svg)](https://github.com/johnnyh1975/ha_denonavr_plus/actions/workflows/typing.yml)

Bug reports, receiver tests, and pull requests are welcome.

| I want to | Do this |
|---|---|
| report a problem | Look into [troubleshooting](docs/TROUBLESHOOTING.md) first, then [open an issue](https://github.com/johnnyh1975/ha_denonavr_plus/issues) with the [diagnostics file](docs/TROUBLESHOOTING.md#get-help) |
| confirm my receiver | [Test the receiver](#test-the-receiver), and share the result |
| change the code | Follow [Change the code](#change-the-code) |
| improve the docs | Edit the page under [docs](docs). Changed a dialog? Take its picture anew with [tools/screenshots/take.mjs](tools/screenshots/take.mjs); its first lines say what it needs |

## Change the code

| Page | What it settles |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | How it is built, with a diagram, and where a change belongs |
| [AGENTS.md](AGENTS.md) | The rules for code, tests, texts, and docs, for people and coding agents alike |

1. **Talk about it first** if it is larger than a fix: open an issue. A new function needs a documented command, or a test on a receiver.
2. **Work on a branch**, one topic per pull request. Never restructure and fix in the same one.
3. **Write the test** that fails without your change. Start from what a receiver really sent.
4. **Run the checks:** `bash scripts/check_all.sh`. The CI runs the same ones.
5. **Open the pull request** and fill in the template: your receiver, its firmware, and whether a coding assistant helped. Both answers are fine.

The maintainer reviews and squash-merges it, and writes the release notes.

### Change a text or a dialog

Many read them on a phone, and only once. [AGENTS.md](AGENTS.md) has the rules (7 and 19 to 22), in short:

- **A field:** one sentence on what it does. The details go in [docs](docs).
- **A repair or an error:** first what to do, then why.
- **Something that overwrites settings:** say before it starts what changes, and how to go back.
- **The pull request:** pictures of the dialog at phone width, light and dark, with example data.

## Working models

| Receiver | Firmware | Status | How we know |
|---|---|---|---|
| Denon AVR-X3600H | 3.88.614 | Works | Protocol verified live by the original author (Home Assistant 2026.7) |
| Denon AVR-X2500H | 3.139.175 | Works | Capability check and receiver test with Dolby Digital Plus, reported by a tester on 2.2.0 ([recording](tests/fixtures/command_test/AVR-X2500H.json)) |
| Denon AVR-X2600H | 3.139.175 | Works | Capability check and receiver tests with PCM and Dolby Digital ([recording](tests/fixtures/command_test/AVR-X2600H.json)) |
| Denon AVR-X2700H | 3.139.175 | Works | Capability check and receiver tests, reported by a tester ([recording](tests/fixtures/command_test/AVR-X2700H.json), reports [3](https://github.com/johnnyh1975/ha_denonavr_plus/discussions/3) and [6](https://github.com/johnnyh1975/ha_denonavr_plus/discussions/6)) |
| Denon AVR-X2800H | 3.139.175 | Works | Capability check and receiver test with stereo AAC, reported by a tester on 2.2.1: 31 commands confirmed, and the crossover selects with *Full range* ([recording](tests/fixtures/command_test/AVR-X2800H.json), [report](https://github.com/johnnyh1975/ha_denonavr_plus/issues/44)) |
| Denon AVR-X1700H | D400-9173-9071-9031 | Works | Volume, zone 2, sound modes and the settings read over HTTP tried by a tester, without HEOS and Music Assistant ([report](https://github.com/johnnyh1975/ha_denonavr_plus/issues/23)); the receiver test has not been reported |
| Marantz AV 20 | 3.139.175 | Works | Receiver test with Auro-3D and Dirac Live, reported by a tester: 37 commands confirmed on 2.2.0 ([recording](tests/fixtures/command_test/AV20.json), [report](https://github.com/johnnyh1975/ha_denonavr_plus/issues/16)), 54 on 2.3.0b5 on a speaker preset with Audyssey ([recording](tests/fixtures/command_test/AV20-audyssey-preset.json)), 47 on one with Dirac Live ([recording](tests/fixtures/command_test/AV20-dirac-preset.json)), both with zone 2, and Back up and restore ([report](https://github.com/johnnyh1975/ha_denonavr_plus/discussions/41)) |
| Denon AVR-X2000 | | Works, with limits | Capability check ([recording](tests/fixtures/capability_check/AVR-X2000.json)). Most settings stay hidden, as on receivers before 2016 in general |
| Denon AVR-X4000 | | Works, with limits | Capability check and receiver tests, reported by a tester ([recording](tests/fixtures/command_test/AVR-X4000.json), [report](https://github.com/johnnyh1975/ha_denonavr_plus/discussions/5)); favorite stations in the source menu since 2.0.9 |
| Denon AVR-X4100W | 6005-0295-6015-07 | Works | Capability check and receiver test with PCM stereo over HDMI, reported by a tester on 2.3.0b5: 25 commands confirmed; zones 2 and 3 in everyday use and the tuner not tried ([recording](tests/fixtures/command_test/AVR-X4100W.json), [report](https://github.com/johnnyh1975/ha_denonavr_plus/discussions/91)) |

**Not in the table?**

- **From 2016 on:** it should work, as the integration adapts to what the receiver reports.
- **Before 2016:** it works with fewer settings.
- **Without a network port:** it cannot be reached.

[Compatibility](docs/COMPATIBILITY.md) has every generation.

<details>
<summary>Siblings that count as checked</summary>

Setup asks no check of them, but nobody has reported on them yet. A report is welcome.

- **AVR-E400**: same protocol document as the AVR-X2000.
- **AVR-X1600H, AVR-S950H, AVR-S750H, AVR-S650H**: Denon's other 2019 receivers, by Denon's app compatibility list.
- **SR6014, SR5014, NR1710, NR1510**: Marantz's 2019 receivers, by Marantz's protocol document for that year.

</details>

**Report your receiver** under
[Receiver reports](https://github.com/johnnyh1975/ha_denonavr_plus/discussions/categories/receiver-reports): model, firmware, and how well it works,
with the diagnostics of a receiver test if you can. Each report goes into this list.

## Test the receiver

**Configure > Test the receiver** takes about six minutes and puts back everything it changes. The
[user guide](docs/USER_GUIDE.md#7-test-a-receiver-model) shows each step.

<p><img src="docs/images/guide/test-5-done.png" alt="The result of a receiver test (example data)" width="440"></p>

**To share the result:**

1. Select the link on the result page. It opens a receiver report with model, firmware, and version. If the fields are empty, fill them in: GitHub
   documents this for issues only.
2. Attach the diagnostics file. Addresses are replaced, but read it before you send it.

Nothing is sent by itself.

### What a command test does

Each command test takes these steps:

1. It reads the setting, and writes a different valid value.
2. It waits up to 2 seconds for the receiver to confirm, and asks again.
3. It writes the old value back, and checks that it is back.

**Leave the receiver alone while it runs.** A change made at the same time can read as a failure.

<details>
<summary>Which settings are tested, and which never</summary>

- **Only read:** about 150 questions, in about a minute and a half. Commands from Home Assistant still go first.
- **Quiet**, about four minutes: tone, Audyssey, surround and picture settings, timers, the display, ECO, Zone 2 levels, and the main zone's volume
  0.5 dB down and back.
- **Audible and visible**, only after you select **Test now**: mute, MultEQ and Dirac, front speakers, speaker preset, HDMI output and audio output,
  output resolution, input mode, volume limit, All Zone Stereo, Zone 2 following the main zone, a Zone 2 quick select, the tuner's frequency and
  preset (only while a zone plays the tuner), and the setup menu opened and closed on the TV.
- **Never:** power, the 12 V triggers, the Bluetooth transmitter, the input, the sound mode, and anything that stores or resets (tuner preset and
  quick select memory, channel level reset, network restart).

</details>

<details>
<summary>What it switches to be able to test</summary>

- **A main zone that is off** is turned on, and off again afterwards. If it does not come on, its settings are skipped.
- **Bass and treble** are tested with tone control on, and picture adjustments in the custom picture mode.
- **What cannot be set quietly** counts as a missing precondition, not as a failure: Audyssey settings with MultEQ off (it needs a calibration), and
  Zone 2 settings with Zone 2 off.
- **A test that is stopped**, because the connection drops or Home Assistant stops, still puts its setting back.

</details>

<details>
<summary>The results in the diagnostics file</summary>

| Result | Meaning |
|---|---|
| *confirmed* | Echo and answer agree |
| *query_only* | No echo, but the receiver reports the new value |
| *echo_only* | An echo, but no answer that confirms it |
| *no_effect*, *rejected* | The receiver kept the old value, or refused |
| *precondition* | Something it needs is missing, named as the reason; *menu_grayed*: the receiver kept the value and its menu grays the setting out |
| *no_value* | The receiver did not report the setting |
| *skipped*, *interrupted* | Not tested, or stopped |

Each one also says whether the old value came back. The file shows, too, how now playing and playback reach the receiver (HEOS or telnet), which fields
are filled, and the last answer to each HEOS command. Titles, artists, and the cover address are left out.

</details>

<details>
<summary>When setup offers the test, and what it remembers</summary>

- **Setup offers it** only for a device that is not a known AV receiver ([Compatibility](docs/COMPATIBILITY.md)). It then runs the first two parts in
  the background, and a message points to the issue. A repair runs all three parts later.
- **At setup**, the integration asks the receiver which model-dependent settings it has, and keeps the answers until the model or firmware changes, or
  a release adds a setting.
- **A test stands in for these questions**, too. Reload the integration to get settings it found.

</details>

### When setup fails

Run the probe on a computer in the same network:

```bash
python3 tools/probe_receiver.py <address>
```

It asks the same questions and more (web pages, HEOS, the setup interface), and changes nothing. It writes a summary and the raw answers, with
addresses and serial numbers replaced.
