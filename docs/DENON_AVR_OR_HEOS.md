# Denon AVR or HEOS in Home Assistant: which integration do I need?

Home Assistant offers two integrations for the same Denon or Marantz receiver.
**Denon AVR Network Receivers** controls the receiver. **Denon HEOS** controls
the music on it. Neither does both.

| You want | Use |
|---|---|
| Power, volume, input and sound mode | **Denon AVR Network Receivers**, built in |
| HEOS speakers, alone or in groups | **Denon HEOS**, built in |
| The receiver and its music in one player, and its settings too | **[Denon AVR Plus](../README.md#installation)**, from the Marketplace |

*This page is by the maintainer of Denon AVR Plus, a community integration.*
[Every difference](#every-difference) is in a chart further down.

## The built-in one is enough if …

… you switch the receiver on, set the volume and pick an input. It is found by
itself and is maintained with Home Assistant. If it does what you need, stay
with it.

Does it lag? Switch on **Use Telnet connection** in its options: changes then
arrive at once instead of every 10 seconds. New setups have it on already.

## One player instead of two

<p><img src="images/guide/one-player.png" alt="The receiver's player with what the linked Apple TV plays, next to volume, source, and sound mode (example data)" width="380" align="right"></p>

With both built-in integrations the receiver shows up twice: one player turns
it on and sets the sound mode, the other has the HEOS favorites, the queue, and the
position in the song. Joining them takes a
[universal media player](https://www.home-assistant.io/integrations/universal/#denon-avr--heos)
written in YAML.

Denon AVR Plus is one integration for the receiver:

- **One player per zone** with power, input, volume, sound mode, and title and
  cover of what plays. On the main zone's you also browse HEOS favorites and
  the queue.
- **The receiver's settings** as switches and sliders: Audyssey, subwoofer and
  speaker levels, HDMI output, graphic EQ, as far as your model has them.
- **Zone 2 in its own room**, as its own device.
- **A *Why no sound?* button** that names the cause.

<br clear="right">

And for everyday use:

| When you … | Denon AVR Plus … |
|---|---|
| watch over an Apple TV or streamer | shows its title and cover on the receiver's player, and can switch to its input when it starts |
| start a film or music | sets input, sound mode, volume and HDMI output with one **activity** |
| cannot follow the voices | makes them clearer with a **Speech clarity** switch |
| get no 4K or HDR on the TV | says why, with **Picture check** |
| do not want it too loud | keeps a **maximum volume** per zone, and has a quiet mode |
| leave the room | turns the zone off, with a fade, once your motion sensors see nobody |
| ask by voice | starts an activity, sets the sound mode or says why it is silent |
| use Music Assistant | shows its queue and library, and puts its music in the zone you choose |

The built-in integrations have none of these for the receiver. Most are
switched on in the options, step by step in the [user guide](USER_GUIDE.md).

## Try it, and go back if you like

Already using the built-in integration? Denon AVR Plus offers to take the
receiver over. Entity IDs, rooms and history stay, and a list shows what to
change in your automations. **Undo the move** gives everything back.

<p><img src="images/guide/move-1-offer.png" alt="The offer to take the receiver over (example data)" width="450"></p>

**[Install Denon AVR Plus](../README.md#installation)** ·
[What changes when you switch](MIGRATING.md) ·
[Is my receiver supported?](COMPATIBILITY.md)

Good to know before you start:

- It is a community project with one maintainer, not part of Home Assistant.
- Not every model has been tested; the list says which.
- Use it instead of Denon AVR Network Receivers, not next to it: many receivers
  take one control connection. Denon HEOS can stay for your other speakers.
- Moving the player from Denon HEOS as well has hardly been tried on real
  installations yet. Make a backup first.

## Every difference

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/comparison-dark.svg">
  <img src="images/comparison-light.svg" alt="Chart of the tables below: what Denon AVR, Denon HEOS, and Denon AVR Plus do fully, partly, or not" width="600">
</picture>

The chart shows the marks of the tables below; the limits are in the tables.
Do not count the marks to find a winner: the maintainer of Denon AVR Plus
chose the rows, and a row you do not need counts for nothing.

**How this was checked:**

- The two built-in integrations were read in the source code of Home Assistant 2026.12 (`denonavr` library 1.3.3,
  `pyheos` 1.0.6) on December 28, 2026, not tried side by side.
- Denon AVR Plus is as of 2.3.0b2. [Not all of it](LIMITATIONS.md#not-tried-on-a-receiver-yet) is confirmed on a receiver.
- Is something wrong? Please [open an issue](https://github.com/johnnyh1975/ha_denonavr_plus/issues).

✓ yes · ◐ partly · – no

<details>
<summary><b>Receivers and connection</b></summary>

| | Denon AVR | Denon HEOS | Denon AVR Plus |
|---|---|---|---|
| Built in, nothing to install | ✓ | ✓ | – from the Marketplace, HACS before 2026.11 |
| Maintained with Home Assistant | ✓ | ✓ | – one maintainer, community project |
| Receivers from 2016 on | ✓ | ◐ the music on them | ✓ |
| Receivers from 2010 to 2015 | ✓ | – they have no HEOS | ◐ with fewer settings; 2010 to 2012 not tested on a receiver yet |
| Mini systems and network players | ◐ many without HEOS | ◐ those with HEOS | – made for AV receivers |
| HEOS speakers and sound bars | – | ✓ | – |
| Found by itself, follows a new address | ✓ | ✓ | ✓ |
| Changes arrive at once | ✓ with telnet, on for new setups; otherwise every 10 seconds | ✓ | ✓ |
| Works without the telnet connection | ✓ | ✓ does not use it | ◐ the players, sound mode, and some settings |

</details>

<details>
<summary><b>Everyday control</b></summary>

| | Denon AVR | Denon HEOS | Denon AVR Plus |
|---|---|---|---|
| Turn on and off | ✓ | – | ✓ |
| Choose the input | ✓ | ◐ HEOS favorites and the inputs HEOS lists | ✓ |
| Volume and mute | ✓ | ✓ | ✓ |
| Sound mode | ✓ | – | ✓ |
| Only the sound modes that fit the signal | – | – | ✓ |
| Zones | ✓ a player each | – | ✓ |
| Each zone a device in its own room | – | – | ✓ |
| Hide and rename inputs | ◐ as set on the receiver | – | ✓ also per zone |
| Quick selects | ◐ by raw command | ◐ by action | ✓ buttons and a select |
| Highest and turn-on volume per zone | – | – | ✓ |
| Quiet mode, fade out, off when the room is empty | – | – | ✓ |

</details>

<details>
<summary><b>Settings of the receiver</b></summary>

| | Denon AVR | Denon HEOS | Denon AVR Plus |
|---|---|---|---|
| Audyssey | ◐ Dynamic EQ, by action | – | ✓ MultEQ, Dynamic EQ, Dynamic Volume, and more |
| Tone, dialogue, and subwoofer level | – | – | ✓ |
| Speaker levels, distances, and crossovers | – | – | ✓ |
| Graphic EQ | – | – | ✓ |
| HDMI output and picture settings | – | – | ✓ |
| Signal, decoder, and speakers in use | ◐ the raw sound mode | – | ✓ sensors |
| Raw commands for the rest | ✓ over HTTP | – | ✓ over telnet, returns the answer |

</details>

<details>
<summary><b>Music and devices on the inputs</b></summary>

| | Denon AVR | Denon HEOS | Denon AVR Plus |
|---|---|---|---|
| Title and cover of network music | ✓ on receivers from 2016 on only with telnet | ✓ | ✓ |
| Position, repeat, and shuffle | – | ✓ | ✓ main zone; on receivers with HEOS |
| HEOS favorites, playlists, and music services | – | ✓ | ✓ main zone |
| Sign in to a HEOS account | – | ✓ | – uses the account the receiver is signed in to |
| HEOS queue | – | ◐ by action | ✓ in the media browser, and by action |
| Groups with other HEOS speakers | – | ✓ | – zone 2 can join the main zone |
| Play a URL or text to speech | – | ✓ | ✓ main zone |
| Announcement, then back to input and volume | – | – | ✓ main zone; HEOS music does not resume |
| What an Apple TV or streamer plays | – | – | ✓ once linked to its input |
| Music Assistant into the zone you choose | – | – | ✓ |
| Radio presets | ◐ shows the station | – | ✓ choose the preset |

</details>

<details>
<summary><b>Automations and voice</b></summary>

| | Denon AVR | Denon HEOS | Denon AVR Plus |
|---|---|---|---|
| Activities such as Film or Music | – | – | ✓ |
| Voice: start an activity, set the sound mode | – | – | ✓ with an AI agent, or sentences to copy (English, German) |
| Ready blueprints | – | – | ✓ five |
| Duck, volume ramp, snapshot and restore | – | – | ✓ |

</details>

<details>
<summary><b>When something is off</b></summary>

| | Denon AVR | Denon HEOS | Denon AVR Plus |
|---|---|---|---|
| Says why there is no sound | – | – | ✓ |
| Says why 4K or HDR is missing | – | – | ✓ |
| Repairs that explain a problem | – | – | ✓ |
| A sensor for problems, for automations | – | – | ✓ |
| Diagnostics to download | ✓ | ✓ | ✓ |
| Shows new receiver firmware | – | – | ✓ |
| Languages | ✓ all of Home Assistant's | ✓ all of Home Assistant's | ◐ eight |

</details>

## Where the built-in ones are ahead

- **Both** come with Home Assistant, are maintained with it, and speak all of
  its languages.
- **Denon AVR Network Receivers** needs the telnet connection for little (on
  receivers from 2016 on, title and cover), and works with many mini systems.
- **Denon HEOS** covers every HEOS device in the home, groups them, and signs in
  to your HEOS account by itself. Keep it for HEOS speakers: Denon AVR Plus
  does not replace it there.

## Common questions

**My receiver cannot be turned on from Home Assistant.** Set **Network
Control** (older models: **IP Control**) to *Always On* in the receiver's
network menu. Every integration that works over the network needs
this, so switching does not help.

**Do I need HEOS without HEOS speakers?** Only for HEOS favorites, playlists,
the queue, and the position in a song on the receiver itself.

**My receiver is from before 2016.** It has no HEOS, so Denon HEOS is no use.
Denon AVR Network Receivers is the safe choice; Denon AVR Plus works from 2010
on, with [fewer models tested](COMPATIBILITY.md#tested-recorded-expected).

**I have a mini system.** Many without HEOS work with Denon AVR Network
Receivers (such as Marantz M-CR611). For a Denon CEOL N10 or N12 use Denon HEOS:
[users report](https://community.home-assistant.io/t/664613)
that the other one cannot set them up. Denon AVR Plus is for AV receivers.

**I have a Marantz.** Same answer. In Home Assistant's list, choose
**Marantz**: it leads to Denon AVR Network Receivers. The infrared and RS-232 entries are for
control without the network.
