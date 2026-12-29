# Compatibility

Which Denon and Marantz receivers work, and what differs between them.

**In short:** AV receivers with a network port from 2010 on should work. From 2016 on, with HEOS, you get everything. Older ones have fewer settings.

| I want to | Go to |
|---|---|
| find my model | [Generations](#generations), [Tested, recorded, expected](#tested-recorded-expected) |
| know what mine can do | [What differs by generation](#what-differs-by-generation) |
| confirm my model | [The receiver test](#the-receiver-test-is-optional) |

## Generations

| Years | Denon, for example | Marantz, for example | Works |
|---|---|---|---|
| **2016 on**, with HEOS | AVR-X…00H, AVR-S…H, AVC-X, AVC-A | SR…12 and newer, NR…08 and newer, AV7703, AV8805 and newer, Cinema | Yes, everything |
| **2014–2016**, without HEOS | AVR-X…100W, AVR-X…200W, AVR-X1300W to X3300W, AVR-S…W | SR…09 to SR…11, NR…05, NR1506, NR1606, NR1607, AV7702, AV8802 | Yes, without HEOS |
| **2013** | AVR-X…000, AVR-E…00, AVR-1713, AVR-1913, AVR-2113CI, AVR-3313 | SR…08, NR…04 | Yes, as 2014–2016 |
| **2010–2012** | AVR-991, AVR-1912, AVR-2112CI, AVR-2312CI, AVR-3311CI, AVR-3312, AVR-4311CI, AVR-4810, AVR-A100 | NR1602, SR5006, SR6006, SR7005, AV7005 | Expected as 2013, but not tested on a receiver yet |

**Not covered:** HEOS speakers, mini systems, and network players, such as the Marantz M-CR510, M-CR603, and M-CR610, and the Denon DRA-N4, DNP-720,
and RCD-N7. Setup offers the receiver test for systems, and some functions may work.

**Not sure about a 2012 model?** Some are in neither list: AVR-4520, Marantz SR…07, NR…03, and AV7701. Add it, and setup shows whether it is known.

## Tested, recorded, expected

| Status | Models |
|---|---|
| **Tested** with the receiver test | 2016 on: AVC-X4700H, AVR-X2500H, AVR-X2600H, AVR-X2700H, AVR-X2800H, AVR-X3400H, AVR-X3600H, Marantz AV 20. 2014–2016: AVR-X4100W. 2013: AVR-X2000, AVR-X4000. |
| **Recorded**: its data is in our tests | 2016 on: AVC-A10H, AVC-X3700H, AVC-X3900H (by [LaserGuruGuy](https://github.com/LaserGuruGuy/denon_avr)), AVC-X8500H, AVR-X4500H, AV7703, NR1609, SR6012. 2014–2016: AVR-X1100W, AVR-X2100W, SR6011. 2013: AVR-1713, AVR-3313, NR1604, SR5008. 2010–2012: AVR-1912, AVR-2312CI, AVR-3311CI, AVR-3312, AVR-4810. |
| **Expected**: same generation, not seen yet | Every other AV receiver from 2010 on, including the 2026 models AVR-S980H, AVR-X2900H, and Marantz CINEMA 50, 60, and 70s Series 2 |

Firmware versions and reports are in [working models](../CONTRIBUTING.md#working-models).

## What differs by generation

The integration picks the right form by itself. There is nothing to set.

| Feature | 2016 on | 2013–2016 | 2010–2012 |
|---|---|---|---|
| What plays from the network | HEOS: with position, repeat, and shuffle | Title, artist, album, and cover | As 2013–2016 |
| HEOS in the media browser, announcements over HEOS, firmware update notice | Yes | No | No |
| Announcements through Music Assistant | Yes | Yes | Yes |
| Graphic EQ, video setup, Amp Assign, video signal | Yes | Not seen | No |
| Audio delay | 0–500 ms | 0–200 ms | 0–200 ms |
| Dynamic Volume | Off, Light, Medium, Heavy | As 2016 | Midnight, Evening, Day |

<details>
<summary>Technical differences, by interface level</summary>

| | 2016 on | 2014–2016 | 2014 entry (AVR-X1100W) | 2013 | 2010–2012 |
|---|---|---|---|---|---|
| Interface level | 0301 | 0300 | 0250 | 0210 | none |
| Web port | 8080 | 80 | 80 | 80 | 80 |
| Auto Lip Sync | `SSALS` | `SSHOSALS` | `SSHOSALS` | `SSHOSALS` | `SSHOSALS` |
| Center level | `PSCLV` | `PSDIL` | `PSDIL` | `PSDIL` | `PSDIL` |
| Restorer | `HI`, `MED`, `LOW` | `HI`, `MED`, `LOW` | `HI`, `MED`, `LOW` | AVR-X, AVR-E: `HI`, `MED`, `LOW`; others `MODE1`–`MODE3` | `MODE1`–`MODE3` |
| Dynamic Volume | as shown above | as 2016 | as 2016 | as 2016 | `NGT`, `EVE`, `DAY` |
| Lowest volume | `MV00` | `MV00` | `MV00` | `MV00` | `MV99` |
| Picture adjustments | three digits | three digits | three digits | two digits | two digits |
| Tuner presets | 01–56 | 01–56 | 01–56 | A1–G8 (AVR-X2000 document) | A1–G8 |
| Functions it names | almost all | almost all | few | few | none |

- Functions a receiver does not name are found by asking it.
- For the restorer, Mode 1 is High and Mode 3 is Low. The AVR-1713 and AVR-3313 name them so, and Denon's 2015 document pairs them so.

</details>

### Receivers from about 2022 on

They have Web Control, and offer more: a 4K/8K format and HDCP per input, a speaker layout in place of Amp Assign, and the connection of each speaker.

**Not tried yet:** writing these setup settings on such a receiver. They are checked against a recorded AVC-X3900H only. What goes over telnet, such as
the volume limit, was confirmed on a Marantz AV 20 and an AVR-X2800H.

<details>
<summary>Details: the newer form of their answers</summary>

- Speakers are present or absent, instead of having a size.
- There are up to four subwoofers.
- Quick selects come in blocks, and auto lip sync as `OPALS`.
- The volume limit has two digits. The AVR-X2700H of 2020 already does that.
- The setup interface is on port 11080.

</details>

### Marantz

Same generations, same commands, with three differences:

- **Smart Select** instead of Quick Select, from 2014 on. Older ones (NR1604, SR5008) have Quick Select.
- **M-DAX** instead of the Restorer.
- **Illumination**, **DAC filter**, and a few others, where the receiver has them.

<details>
<summary>Details: the commands</summary>

- Smart Select is `MSSMART` and `Z2SMART`, from interface level 0300 on.
- M-DAX is `PSMDAX` with Off, Low, Mid, and High. From level 0300 on, receivers list it under the name Restorer. The integration shows it as M-DAX only.

</details>

<a id="how-a-receiver-is-recognised"></a>

## How a receiver is recognized

There is no list of models. The receiver describes itself, and the integration reads its generation, brand, and functions.

<details>
<summary>Details: what is read, from 2013 on and before</summary>

**From 2013 on**, `Deviceinfo.xml` tells:

- **Interface level** (`CommApiVers`): the generation. It sets the web port and how some values are written.
- **Brand** (`BrandCode`): Denon or Marantz.
- **Kind of device** (`ProductCategory`): AV receiver, or a system such as a network CD receiver (2).
- **Functions**: zones, inputs, Audyssey, video setup, and more. They decide which entities there are. Receivers before 2014 list few, so the
  integration also asks over telnet.

**From 2010 to 2012**, the file does not exist. As the official integration does, this one reads:

- Model, manufacturer, and serial number from the UPnP description on port 8080. The serial number identifies the receiver, as there is no MAC address.
- Inputs, their names, which are in use, and the sound modes from `formMainZone_MainZoneXml.xml`.
- Zones from the answers to `Z2?` and `Z3?`, and every setting from its telnet answer.

</details>

More in [docs/protocol](protocol/README.md): [interface levels](protocol/01-overview.md#interface-levels-commapivers),
[value encodings](protocol/03-command-reference.md#differences-between-protocol-versions), and
[receivers before 2013](protocol/models/before-2013.md).

## The receiver test is optional

Known receivers need no test. **Configure > Test the receiver** is worth running:

- to confirm a model that is not tested yet, and [share the result](USER_GUIDE.md#7-test-a-receiver-model)
- after a firmware update
- when a setting does not behave, before you open an issue

Setup offers it, and a repair asks for it, only for a device that is not known: a system, or a new generation.

**Results from 2010–2012 and 2014–2016 help most.** There are none so far.
