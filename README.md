# Denon AVR Plus

[![Version](https://img.shields.io/badge/Version-2.4.0b1-brightgreen.svg)](https://github.com/johnnyh1975/ha_denonavr_plus/releases)
[![HA Version](https://img.shields.io/badge/HA-2026.8%2B-blue.svg)](https://www.home-assistant.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/LICENSE)
[![Downloads](https://img.shields.io/github/downloads/johnnyh1975/ha_denonavr_plus/total?label=downloads)](https://github.com/johnnyh1975/ha_denonavr_plus/releases)

**Your Denon or Marantz receiver in Home Assistant, completely: the receiver and its HEOS music in one integration.** For AV receivers from 2010 on, over your local network. [Does mine work?](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/docs/COMPATIBILITY.md)

![A dashboard with what plays on the receiver, its volume, source, and sound mode, and zone 2 (example data)](https://raw.githubusercontent.com/johnnyh1975/ha_denonavr_plus/main/docs/images/guide/dashboard.png)

[Install](#installation) · [First steps](#first-steps) · [Documentation](#documentation) · [Denon AVR, HEOS, or this one?](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/docs/DENON_AVR_OR_HEOS.md) · [Forum](https://community.home-assistant.io/t/1036327)

<a id="compared-with-the-official-integrations"></a><a id="and-the-heos-integration"></a>

**Already using Denon AVR Network Receivers or Denon HEOS?** Denon AVR Plus offers to take the receiver over, with its entity IDs, rooms, and history, and gives it back when you undo the move. [What changes when you switch](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/docs/MIGRATING.md)

<a id="why-denon-avr-plus"></a>

## Five questions, one receiver

| | Your question | What you get |
|---|---|---|
| **Playing** | What is on? | One player for the receiver and the devices on its inputs |
| **Activities** | How do I start a film? | One choice for input, sound, and volume |
| **Zones** | What about the other rooms? | Each zone as its own device, in its own room |
| **Settings** | Can I change the sound? | Audyssey, speakers, picture, and EQ as switches and sliders |
| **Help** | Why is it silent? | A button that names the cause |

### Playing

Link the Apple TV or streamer on an input: the receiver's player shows its title and cover, and controls it.

<img src="https://raw.githubusercontent.com/johnnyh1975/ha_denonavr_plus/main/docs/images/guide/more-info-linked.png" alt="The receiver's player with the title, cover, and position of what the linked Apple TV plays (example data)" width="300">

### Activities

*Film* or *Music* turns the zone on and sets the input, sound mode, volume, and more at once.

<img src="https://raw.githubusercontent.com/johnnyh1975/ha_denonavr_plus/main/docs/images/guide/activity-buttons.png" alt="The activities Film, Music, and TV as buttons above the receiver's volume, source, and sound mode (example data)" width="420">

### Zones

Zone 2 has its own player, volume, and room. Music there leaves the film in the main zone alone.

<img src="https://raw.githubusercontent.com/johnnyh1975/ha_denonavr_plus/main/docs/images/guide/zone-in-its-room.png" alt="Zone 2 as a device in the kitchen (example data)" width="520">

### Settings

Only what your receiver has shows up. What you rarely need stays hidden until you want it.

<img src="https://raw.githubusercontent.com/johnnyh1975/ha_denonavr_plus/main/docs/images/guide/audio-settings.png" alt="Audio settings of the receiver, such as bass, Dynamic EQ, MultEQ, and subwoofer level (example data)" width="340">

### Help

**Why no sound?** names the cause and fixes what it can. **Picture check** says why 4K or HDR does not reach the TV.

<img src="https://raw.githubusercontent.com/johnnyh1975/ha_denonavr_plus/main/docs/images/guide/why-no-sound.png" alt="Why no sound? found the main zone muted and turned the sound on again (example data)" width="380">

### And also

- **HEOS** favorites, playlists, and the queue, without a second integration.
- **Voices you can follow**, with the **Speech clarity** switch.
- **Quiet when it matters**: a maximum volume per zone, quiet mode, and a fade before off.
- **Off by itself** when nobody is in the room.
- **[Back up and restore](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/docs/OPTIONS.md#back-up-and-restore)** the settings for sound, speakers, and EQ.
- **Music Assistant** plays in [the zone you choose](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/docs/MUSIC_ASSISTANT.md). There is also [a provider for Music Assistant](https://github.com/johnnyh1975/ma-denon-avr) itself.
- **For automations**: [actions](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/docs/ACTIONS.md), [blueprints and an example dashboard](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/docs/AUTOMATIONS.md), and [voice assistants](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/docs/VOICE.md).
- **Eight languages**, with entity IDs in English everywhere.

## Safe to try

- **Undo the move** gives the receiver back to the integration it came from.
- **Local**: no account, no cloud service of its own, no telemetry. [What it connects to](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/SECURITY.md#what-the-integration-talks-to)
- **It never sets a zone louder** than the maximum volume you choose.
- **When the control connection drops**, power, volume, mute, and source keep working.

Not every model and function has been tried on a receiver yet: [tested models](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/docs/COMPATIBILITY.md#tested-recorded-expected), [limitations](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/docs/LIMITATIONS.md).

## Installation

You need Home Assistant **2026.8** or newer, and [network standby](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/docs/USER_GUIDE.md#1-before-you-start) switched on in the receiver.

1. Install **Denon AVR Plus**.

   - Home Assistant 2026.11 and newer, in the Marketplace:

     [![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=johnnyh1975&repository=ha_denonavr_plus&category=integration)

   - Older versions, in HACS:

     [![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=johnnyh1975&repository=ha_denonavr_plus&category=integration)

2. Restart Home Assistant.
3. Add the receiver. It usually shows up under **Settings > Devices & services > Discovered**. If not, enter its address:

   [![Open your Home Assistant instance and start setting up Denon AVR Plus.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=denonavr_plus)

If a button does not work, see [Installing without the buttons](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/docs/INSTALLING.md).

<a id="get-started"></a>

### First steps

1. **[Look around](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/docs/USER_GUIDE.md#3-find-your-way-around)**: the receiver, its zones, and its settings.
2. **[Set a maximum volume](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/docs/USER_GUIDE.md#volume)** and choose the inputs you want to see.
3. **[Link the devices on its inputs](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/docs/USER_GUIDE.md#playback)**, such as an Apple TV.
4. **[Create an activity](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/docs/USER_GUIDE.md#activities)** for what you do most.

## Documentation

<a id="supported-receivers"></a>

| I want to | Page |
|---|---|
| set it up and use it, step by step | [User guide](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/docs/USER_GUIDE.md) |
| know whether my receiver works | [Compatibility](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/docs/COMPATIBILITY.md) |
| choose between Denon AVR, HEOS, and this one | [Which integration do I need?](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/docs/DENON_AVR_OR_HEOS.md) |
| switch from the built-in integration | [Switching](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/docs/MIGRATING.md) |
| change an option | [Options](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/docs/OPTIONS.md) |
| build an automation, a dashboard, or a card | [Automations and dashboards](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/docs/AUTOMATIONS.md), [Actions](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/docs/ACTIONS.md), [Entities](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/docs/ENTITIES.md), [Cards](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/docs/CARDS.md) |
| play Music Assistant, or control it by voice | [Music Assistant](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/docs/MUSIC_ASSISTANT.md), [Voice assistants](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/docs/VOICE.md) |
| solve a problem | [Troubleshooting](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/docs/TROUBLESHOOTING.md), [Known limitations](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/docs/LIMITATIONS.md) |
| know how it works | [How it works](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/docs/HOW_IT_WORKS.md), [Protocol](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/docs/protocol/README.md) |

## Upgrading and removing

- **Before you upgrade**, see [what changes](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/docs/UPGRADING.md).
- **Before you remove it**, use **Undo the move** if you took the receiver over. Then follow [Removing](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/docs/REMOVING.md).

## Help and contributing

- **Questions and ideas**: [community forum](https://community.home-assistant.io/t/1036327)
- **Bugs and requests**: [GitHub issues](https://github.com/johnnyh1975/ha_denonavr_plus/issues)
- **Your receiver works, or does not**: [report it](https://github.com/johnnyh1975/ha_denonavr_plus/discussions/categories/receiver-reports)
- **Security**: [report privately](https://github.com/johnnyh1975/ha_denonavr_plus/security/advisories/new)
- **Code and translations**: [CONTRIBUTING.md](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/CONTRIBUTING.md)
- **What is new**: [release notes](https://github.com/johnnyh1975/ha_denonavr_plus/releases)

An independent, unofficial project, not affiliated with Denon, Marantz, or HEOS. Based on [Denon AVR](https://github.com/LaserGuruGuy/denon_avr) by LaserGuruGuy.
[MIT license](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/LICENSE) · [Credits and trademarks](https://github.com/johnnyh1975/ha_denonavr_plus/blob/main/docs/CREDITS.md)
