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

## The built-in one is enough if …

… you switch the receiver on, set the volume and pick an input. It is found by
itself and is maintained with Home Assistant. If it does what you need, stay
with it.

Does it lag? Switch on **Use Telnet connection** in its options: changes then
arrive at once instead of every 10 seconds. New setups have it on already.

## One player instead of two

<img src="images/guide/one-player.png" alt="The receiver's player with what the linked Apple TV plays, next to volume, source and sound mode" width="380" align="right">

With both built-in integrations the receiver shows up twice: one player turns
it on, the other knows the song. Joining them takes a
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

<img src="images/guide/move-1-offer.png" alt="The offer to take the receiver over" width="450">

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

## Common questions

**My receiver cannot be turned on from Home Assistant.** Set **Network
Control** (older models: **IP Control**) to *Always On* in the receiver's
network menu. Every integration that works over the network needs
this, so switching does not help.

**Do I need HEOS without HEOS speakers?** Only for HEOS favorites, playlists
and the queue on the receiver itself.

**My receiver is from before 2016.** It has no HEOS, so Denon HEOS is no use.
Denon AVR Network Receivers is the safe choice; Denon AVR Plus works from 2010
on, with [fewer models tested](COMPATIBILITY.md#tested-recorded-expected).

**I have a mini system.** Many without HEOS work with Denon AVR Network
Receivers (such as Marantz M-CR611). For a Denon CEOL N10 or N12 use Denon HEOS:
[users report](https://community.home-assistant.io/t/denonavr-doesnt-function-with-rcd-n10/798015)
that the other one cannot set them up. Denon AVR Plus is for AV receivers.

**I have a Marantz.** Same answer. In Home Assistant's list, pick Denon AVR
Network Receivers under Marantz; the infrared and RS-232 entries are for
control without the network.

**More detail?** The [full comparison](../README.md#compared-with-the-official-integrations)
lists every difference.
