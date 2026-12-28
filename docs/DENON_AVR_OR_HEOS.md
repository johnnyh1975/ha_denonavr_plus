# Denon AVR or HEOS in Home Assistant: which integration do I need?

Home Assistant finds a Denon or Marantz receiver and offers two integrations
for the same box: **Denon AVR Network Receivers** and **Denon HEOS**. They do
different jobs. This page says which one you need, when both, and when a third
one, Denon AVR Plus, is worth a look.

*Written by the maintainer of Denon AVR Plus, a community integration. For
many homes the built-in ones are enough, and this page says when. As of
December 2026, Home Assistant 2026.12.*

## The short answer

| You have or want | Use |
|---|---|
| A receiver to switch on and off, with volume, input and sound mode | **Denon AVR Network Receivers** (built in) |
| HEOS speakers such as Denon Home, but no receiver | **Denon HEOS** (built in) |
| The receiver, and HEOS favorites, playlists and the queue on it | Both built-in ones, or **Denon AVR Plus** alone |
| The receiver in a group with HEOS speakers | **Denon HEOS** for the group, plus one of the other two for the receiver |
| The receiver's settings too: Audyssey, speaker levels, HDMI output, graphic EQ | **Denon AVR Plus** |
| An AV receiver from before 2016 | **Denon AVR Network Receivers**; Denon AVR Plus works too, with fewer settings than on newer ones |
| A mini system without HEOS (Marantz M-CR611, Denon RCD-N9 …) | **Denon AVR Network Receivers**; Denon AVR Plus is made for AV receivers |
| A mini system with HEOS (Denon CEOL N10, N12) | **Denon HEOS**; it cannot switch the system on or off. Users report that Denon AVR Network Receivers does not connect to these |

Marantz receivers use the same integrations: under "Marantz" in Home
Assistant's list, choose **Marantz**, which leads to Denon AVR Network
Receivers. The RS-232 and infrared entries under Denon and Marantz are for a
serial cable or an infrared transmitter, not for the network.

## What each one does

| | Denon AVR Network Receivers (`denonavr`) | Denon HEOS (`heos`) | Denon AVR Plus (`denonavr_plus`) |
|---|---|---|---|
| **Made for** | The receiver | Every HEOS device in the home | The receiver, with its HEOS |
| **Comes from** | Home Assistant, built in | Home Assistant, built in | The Marketplace (HACS before 2026.11), one maintainer |
| **Power, input, sound mode** | Yes | No power or sound mode; inputs as a source | Yes |
| **Zones 2 and 3** | A media player each, switched on in the options | No | A device each, for its own room |
| **What plays** | Title, artist and cover of network sources | The same, with position, queue, repeat and shuffle | As `heos`, on the receiver's own player |
| **HEOS favorites and playlists** | No | Yes | Yes |
| **Groups with HEOS speakers** | No | Yes | No, that stays with `heos` |
| **Receiver settings** | Dynamic EQ; the rest as raw commands | No | As switches, selects and numbers |
| **When there is no sound** | – | – | A *Why no sound?* button names the cause |

HEOS is in most receivers from 2016 on. An older receiver has nothing for the
HEOS integration to find.

## When the built-in integration is enough

Stay with **Denon AVR Network Receivers** if you

- want one media player per zone and nothing more,
- prefer what ships with Home Assistant and is maintained with it, or
- have it running and miss nothing.

With *Use Telnet connection* on in its options (the default for new setups),
it updates live, as Denon AVR Plus does. If yours lags, switch that on first:
without it, the integration asks the receiver every 10 seconds.

## When you need both, and what that means

`denonavr` knows the receiver, `heos` knows the music. With both, the receiver
has two media players: one switches it on and selects the input, the other
plays favorites and playlists. The queue is there through actions such as
`heos.get_queue`, not in the media browser. That works, and the two do not get
in each other's way. To see them as one, Home Assistant describes a
[universal media player](https://www.home-assistant.io/integrations/universal/#denon-avr--heos)
that combines them; you set it up in YAML, per receiver.

## When Denon AVR Plus is worth it

- You want **one player** with input, volume, sound mode and what plays,
  without a universal media player, and the HEOS queue in its media browser.
- You want to **change settings** from a dashboard or an automation: Audyssey,
  subwoofer and speaker levels, dialogue, HDMI output, graphic EQ. What shows
  up depends on what your receiver has.
- You use **zone 2 in another room** and want it there as its own device.

What speaks against it: it is a community project with one maintainer, not part
of Home Assistant; you install and update it from the Marketplace; and
[not every receiver model has been tested](COMPATIBILITY.md#tested-recorded-expected).

Use only one of `denonavr` and Denon AVR Plus for a receiver: many receivers
accept a single control connection. Denon HEOS can stay on next to either.

**Trying it is reversible.** Denon AVR Plus can take over the entity IDs, rooms
and history of the official integration, and **Configure → Undo the move** gives
them back. Make a backup first, above all if you also move the player from
Denon HEOS: that part has not been tried on a real HEOS installation yet.
[What changes when you switch](MIGRATING.md)

## Common questions

**The receiver cannot be switched on from Home Assistant, or is unavailable
when it is off.** This is usually a setting on the receiver, not the
integration: in standby it must stay on the network. Set **Network Control**
(older models: **IP Control**) to *Always On* in its network menu. Another
integration does not change that.

**Do I need HEOS if I have no HEOS speakers?** No. It adds HEOS favorites,
playlists and the queue on the receiver itself. If you play music another way,
leave it out.

**Do I need a HEOS account?** Only for favorites, playlists and streaming
services. Volume, play and pause work without one.

**The Audyssey MultEQ app cannot connect. Why?** Home Assistant holds the
receiver's control connection. With `denonavr`, switch off *Use Telnet
connection* in its options while you use the app; with Denon AVR Plus, switch on
**HTTP only** under **Configure → Connection**. Until you switch it back,
changes show up with a delay, and Denon AVR Plus has fewer settings.

**And Music Assistant?** It plays to the receiver over HEOS, AirPlay or DLNA,
whichever integration you choose here. There is also a
[provider made for these receivers](https://github.com/johnnyh1975/ma-denon-avr),
with a player per zone.

## Links

- Built in: [Denon AVR Network Receivers](https://www.home-assistant.io/integrations/denonavr/) ·
  [Denon HEOS](https://www.home-assistant.io/integrations/heos/)
- Denon AVR Plus: [overview and installation](../README.md#installation) ·
  [full comparison](../README.md#compared-with-the-official-integrations) ·
  [user guide](USER_GUIDE.md)
