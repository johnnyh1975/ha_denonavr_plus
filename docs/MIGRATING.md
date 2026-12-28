# Switching from the official integration

For you if the receiver runs in Home Assistant's own **Denon AVR Network Receivers** (`denonavr`), maybe with **Denon HEOS** (`heos`). Your entity
IDs, rooms, and history come along, and you can undo the move.

Not sure you need to? See [Denon AVR or HEOS, which one do I need?](DENON_AVR_OR_HEOS.md)

<p><img src="images/guide/move-1-offer.png" alt="The offer to take the receiver over (example data)" width="440"></p>

| I want to know | Go to |
|---|---|
| what stays the same | [What stays the same](#what-stays-the-same) |
| what I have to change | [What changes](#what-changes) |
| what replaces my scripts | [What you get](#what-you-get) |
| how to do it, and how to go back | [Switch](#switch), [Going back](#going-back) |

## What stays the same

- **Entity IDs** of the media players, with their names, rooms, and history. Automations, scripts, and dashboards that use them keep working.
- **Room and name** of the receiver.
- **Zones** that were off stay off.
- **Volume levels**: `volume_set` with 0.4 sounds as loud as before.

## What changes

After the move, a repair lists every place in your automations and scripts that works differently, with what replaces it. It changes nothing itself: submit it once you have changed them.

<p><img src="images/guide/move-3-check.png" alt="The repair with two places in an automation, and what replaces them (example data)" width="440"></p>

| Before | After |
|---|---|
| `denonavr.get_command` | An entity from the [table below](#what-you-get), or `denonavr_plus.send_command` |
| `denonavr.set_dynamic_eq` | `switch.turn_on` and `switch.turn_off` on *Dynamic EQ* |
| `denonavr.update_audyssey` | Nothing: the values update themselves |
| Attribute `sound_mode_raw` | Nothing: the media player has it here, too |
| Attribute `dynamic_eq` | The *Dynamic EQ* switch |
| Sound modes `MOVIE`, `MUSIC`, `GAME` | The *Sound Mode Group* select. The media player lists the receiver's own modes. |

**Two things to check by hand:**

- **The network input** is called *Network* here, and *HEOS Music* in the official integration. The repair does not list automations that use the name.
- **Raw commands** are the telnet command itself, not a URL. Instead of `/goform/formiPhoneAppDirect.xml?PSSWL 50`, write `PSSWL 50`.
  [Send command](ACTIONS.md#send-command-denonavr_plussend_command) can also return the answer.

## What you get

What people build with scripts, a second integration, or a universal media player, and what takes its place.

| You want to | Official integrations | Denon AVR Plus |
|---|---|---|
| See what plays, with input and sound mode | Two players, or a universal media player | One media player per zone |
| Set the subwoofer or a channel level | `get_command` with `PSSWL` or `CV…` | *Subwoofer Level*, and one level per speaker |
| Switch the speaker preset | `get_command` with `SPPR` | *Speaker Preset*, where the receiver has it |
| Switch the HDMI output | `get_command` with `VSMONI` | *HDMI Video Output* |
| Set Audyssey by time or source | `set_dynamic_eq`, the rest by `get_command` | *Dynamic EQ*, *MultEQ*, *Dynamic Volume*, and more |
| Set bass, treble, dialog, LFE, or audio delay | `get_command` | Numbers with the receiver's own ranges |
| Read the mute state | An attribute | Updated at once, also from the remote |
| Use quick selects 1–4 | `get_command` with `MSQUICK` | A button each, named as on the receiver |
| Choose the sound mode by the signal | An automation on `sound_mode_raw` | [Sound by signal](OPTIONS.md#sound-by-signal) |
| Play Music Assistant in zone 2 | `denonavr`, `heos`, and a script in between | [Music plays in](MUSIC_ASSISTANT.md) |

Most settings start disabled. Enable what you need [on the device page](USER_GUIDE.md#3-find-your-way-around).

## The HEOS integration

Denon AVR Plus offers to take the receiver's player over from **Denon HEOS**, too. Other HEOS speakers stay there.
[What happens in which case](USER_GUIDE.md#from-denon-heos)

## Switch

1. [Install Denon AVR Plus](INSTALLING.md).
2. Add the receiver. It usually shows up under **Settings > Devices & services > Discovered**.
3. Select **Take over**, or **Take over both** if Denon HEOS is there as well. The old entry is disabled, not deleted.
4. Work through the repair that lists what to change.

**Want to look first?** Select **Set up separately**, and a repair offers the move later. Do not run both for long: the receiver takes
[one control connection](HOW_IT_WORKS.md#one-control-connection).

## Going back

Select **Configure > Undo the move**. The entities return with their entity IDs, the old entry is enabled again, and Denon AVR Plus is disabled.

## Questions

### The official integration stopped connecting after a firmware update. Can I switch?

Yes. The old entry does not have to work for the move.

On some receivers, port 80 redirects to HTTPS after an update ([AVR-S750H](https://github.com/home-assistant/core/issues/163759)) or answers with
error 403 ([NR1711](https://github.com/home-assistant/core/issues/163078)). Denon AVR Plus uses ports 8080 and 23 instead.

It runs on an AVR-X1700H. Nobody has reported on an AVR-S750H, AVR-S760H, or NR1711 yet, so [a report](https://github.com/johnnyh1975/ha_denonavr_plus/issues) helps.

### The AVR Remote app no longer connects. Why?

Many receivers take one telnet connection, and Home Assistant holds it, with either integration
([example](https://github.com/home-assistant/core/issues/158794)).

Switch on **HTTP only** under **Configure > Connection**. The app can connect again, and Home Assistant has
[fewer settings and a delay](OPTIONS.md#connection).

### My model is not on the tested list. Does it work?

Probably, from 2010 on. See [Compatibility](COMPATIBILITY.md). The [receiver test](USER_GUIDE.md#7-test-a-receiver-model) shows in a few minutes what
works.

### Anything else?

Ask in the [discussions](https://github.com/johnnyh1975/ha_denonavr_plus/discussions), or open an
[issue](https://github.com/johnnyh1975/ha_denonavr_plus/issues).
