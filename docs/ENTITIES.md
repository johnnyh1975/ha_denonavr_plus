# Entities

What each entity shows and does, by the device it is on. You see only what your
receiver has. The receiver's settings are explained in its manual; this page says
what is special here.

| I want to | Go to |
|---|---|
| find a setting that does not show up | [Enabled and disabled](#enabled-and-disabled-entities) |
| know what the player can do | [Media player](#media-player) |
| know what a button or switch does | [Receiver and zones](#receiver-and-zones) |
| change sound, speakers, or picture | [Settings](#settings-on-the-sub-devices) |
| see the signal, resolution, or HDR | [Signal and diagnostics](#signal-and-diagnostics) |

## Devices

- **The receiver** has what you use while listening.
- **Each zone** is its own device, for its own room.
- **Sub-devices** hold the settings, as the receiver's own menu groups them: Audio,
  Video, Picture, Speakers, Graphic EQ, and Inputs (newer receivers).

![The receiver's device page (example data)](images/guide/device-page.png)

<details>
<summary>Details: rooms and names</summary>

- A sub-device without a room takes the receiver's, and moves along with it. One you put
  in another room stays there. Zones keep a room of their own.
- When a zone's name on the receiver (Zone Rename) matches a room in Home Assistant, the
  zone goes there once, while it has no room. Case, spaces, and umlauts do not matter:
  *Kueche* finds *Küche*. No room is created. Confirmed on an AVR-X2600H.
- **Firmware** on the device page includes the DTS decoder's version where it is reported,
  for example `3.139.174 (DTS 4.30.10.15)`. The hardware is the HEOS network module. The
  model ID, such as `CommApiVers 0301`, names the [generation](COMPATIBILITY.md#generations).

</details>

## Enabled and disabled entities

A receiver has well over a hundred settings, so only what you change while listening
starts enabled:

- the media players, volumes in dB, activities, and sound mode selects
- quick selects, and the main zone's quick select buttons
- tone, Dynamic EQ, Dynamic Volume, Dynamic Compression, MultEQ, and Cinema EQ
- center level, dialog control, subwoofer on/off, and subwoofer level
- All Zone Stereo, sleep timer, and dimmer
- decoder, connectivity, input resolution, and HDR

Everything else starts disabled, such as speaker and video setup, the graphic EQ, and the
sensors that change with every track and would fill the history.

**To show more**, enable a single entity on its device page (*+N disabled entities*), or a
whole group under **Configure > Entities**. Home Assistant keeps your choice.

<details>
<summary>Details: channel levels follow the speakers</summary>

- When you remove a speaker on the receiver, its level is disabled. When you set it up
  again, the level comes back if you use channel levels.
- A level you disabled yourself stays disabled.
- The Speakers group shows the levels of the speakers the receiver has.

</details>

## Media player

One per zone: power, volume, mute, and input. The main zone also has the sound mode.

| When it plays | It shows |
|---|---|
| network music on a receiver with HEOS | title, artist, album, cover, position, repeat, shuffle |
| network music without HEOS | title, artist, album, cover, elapsed time |
| an input with a [linked player](OPTIONS.md#playback) | what that player shows, and its buttons control it |
| the tuner | the station, and the preset; skip goes through the presets |
| another input | the input with its own picture, the sound mode, and the signal |

<p><img src="images/guide/more-info-linked.png" alt="The player on the input of a linked Apple TV (example data)" width="440"></p>

- **Media browser**: inputs, quick selects, and tuner presets. With HEOS also favorites,
  playlists, music services, local servers, and the queue. Linked players have a folder.
- **Zones as a group**: join zone 2 to the main zone, and it follows every change of input.
- **Announcements** (main zone): turn the zone on, play at the announcement volume, and put
  power, input, volume, and mute back.
- **Search by voice**: see [Voice assistants](VOICE.md).

<details>
<summary>Details: playing media and HEOS</summary>

- On receivers with HEOS, the main zone plays any URL and Home Assistant's media sources.
  This has not been tried on a receiver yet. Other zones hear it by joining the main zone.
- Albums and playlists play as a whole: now, next, at the end, or replacing the queue
  (`enqueue` of `play_media`). Tracks and stations play alone.
- `play_media` takes a favorite or quick select by name or number, for example
  `media_content_type: favorite`, `media_content_id: Bayern 3`. For a tuner preset, play
  `tuner_preset/01`. Named presets are found by their name too.
- Zone 2 has its own quick selects in the browser. Folders are in pages of 50.
- Favorites need the receiver signed in to a HEOS account, which the HEOS app normally has
  done. This integration asks for no account.
- `app_name` is the HEOS service, such as TuneIn, and `media_channel` the station. A
  playback error raises a repair until something plays again.
- A zone in standby turns on when you choose an input, a sound mode, or something to play.

</details>

<details>
<summary>Details: tuner, zones, and buttons</summary>

- On DAB, the program type stands in for the artist and the ensemble for the album, as far
  as the receiver reports them. Scrolling text and slideshow stay on its screen.
- Play, pause, and skip show only while a network source or linked player plays; on the
  tuner, skip only. Receivers without HEOS take them over telnet.
- Zone 2 on the main zone's input or a network source shows what plays there, with its
  buttons.
- Leaving a group keeps the current input. Only the main zone leads.
- The input list also has the quick selects, and favorite stations on receivers from 2012 to
  2014.

</details>

<details>
<summary>Details: announcements</summary>

- Text to speech (`tts.speak`) and voice assistants use them. `extra: {volume: 0.5}` sets
  the volume for one call.
- The sound mode follows the input. HEOS music that played before does not resume.
- Without HEOS, they play through the linked
  [Music Assistant](MUSIC_ASSISTANT.md#announcements) player. Music Assistant's own music goes
  on afterwards. Not yet tried on a receiver.

</details>

## Receiver and zones

### For every day

- **Volume** (per zone): in dB, as on the receiver's display.
- **Sound Mode Group** and **Sound Mode**: a group (Movie, Music, Game, Pure) and the modes in
  it that fit the signal.
- **Quick Select**: a select, and a button per preset. The buttons are easier for
  dashboards, Apple Home, and voice.
- **Activity** (select, per zone with [activities](OPTIONS.md#activities)): starts one. It
  shows nothing once the zone turns off or leaves the input.
- **Activity** (sensor, per zone): what the zone plays in one word, for automations: *off*,
  *announcement*, *music*, *radio*, *film*, *TV*, *game*, or *on*.
- **Speech clarity**: raises voices. Off puts back only what it changed.
- **Quiet mode**: see [the option](OPTIONS.md#quiet-mode).
- **Mute all zones** and **All zones off**: for a goodnight button.
- **Sleep Timer**, **Dimmer**, **All Zone Stereo**

### When something is off

- **Why no sound?** (button, per zone): names the cause and fixes what it safely can. See
  [what it checks](ACTIONS.md#why-no-sound-denonavr_pluswhy_no_sound).
- **Picture check** (button): says why 4K or HDR does not reach the TV. See
  [what it checks](ACTIONS.md#picture-check-denonavr_pluspicture_check).
- **Recover audio** (button, starts disabled): standby and back on, for a receiver that has
  lost its sound.

### Music and radio

- **Network Music** (switch, per zone): on turns the zone on and to the network input. Off
  turns it off only while it still plays the network.
- **Music plays in**, with **Music**, **Music volume**, and **Music muted**: puts network
  music in the zone you choose. See [Music Assistant](MUSIC_ASSISTANT.md).
- **Tuner preset** and **Tuner frequency** (start disabled): choosing one turns the main zone
  on and to the tuner. Not yet tried on a receiver.
- **Add station to favorites** (button, starts disabled): the radio station HEOS plays now.
  Not yet tried on a receiver.
- **Favorites** (sensor, starts disabled): how many HEOS favorites and quick selects there are,
  with their names as attributes.

### Zone 2 and zone 3

- Sleep timer, front levels, quick selects, auto standby, HDMI audio, and volume limit,
  where the receiver answers them.
- On larger models also bass, treble, high-pass filter, and stereo or mono. These start
  disabled and are not confirmed on a receiver yet.

<details>
<summary>Details: activity sensor, speech clarity, all zones</summary>

- **The Activity sensor** goes by the linked player's media type while it plays or pauses, then
  by the input: tuner and HEOS stations are *radio*, network inputs *music*, the game, TV, and
  cable inputs *game* and *TV*, disc players *film*. A renamed input keeps its meaning.
- **The Activity select** survives a restart while the zone is still on the input. An
  announcement ends nothing.
- **Speech clarity** sets the Dialogue Enhancer to medium, or raises the center level by 3 dB
  (at most +12 dB) where there is none. It also sets Dynamic Volume to medium where that was off.
- It remembers what it changed over a restart, and puts back a setting you change in between,
  too. If the receiver refuses a step, the switch stays on: on again tries the rest, off again
  puts back what is left.
- **Mute all zones** and **All zones off** use each zone's own player, so limits and the logbook
  apply. The main zone goes last. If one fails, the others still follow, and you get an error.

</details>

<details>
<summary>Details: sound modes, tuner presets, Music plays in</summary>

- The sound mode group follows the receiver when it changes there.
- Some receivers, such as the AVR-X2600H, have no command for a mode with an upmixer (*Dolby
  Audio - DD + DSur*). It is then picked by its number in the receiver's list, as Denon's app
  does, or by stepping through the modes, as the knob does.
- **Tuner presets** are 01–56 or A1–G8. Where the receiver names them, the option includes the
  name (`01 MNM`) and changes with the station stored there. In automations, play
  `tuner_preset/01` instead. Both tuner entities are unknown while no zone plays the tuner.
- **Music plays in**: changing the choice while music plays moves it. The receiver has one network
  stream, so zones share it. With all zones, the volume shows the main zone's and moves every
  zone by as much. The choice survives a restart.
- **Network Music** and **Music plays in** start disabled and show up once a player is linked to
  the network input. One you disabled yourself stays disabled.

</details>

## Settings on the sub-devices

| Device | What is there |
|---|---|
| **Audio** | tone, Audyssey (MultEQ, Dynamic EQ, Dynamic Volume, LFC), Dynamic Compression, Dialog Control, center and subwoofer level, LFE, audio delay, restorer or M-DAX, Input Mode |
| **Speakers** | a level and distance per speaker, crossovers, sizes, subwoofers, Front Speaker, Amp Assign or speaker layout, Reset Channel Levels |
| **Video** | HDMI output and audio, resolution, video mode, aspect ratio, HDMI setup (CEC, ARC, pass-through), on-screen display, 4K format |
| **Picture** | picture mode, contrast, brightness, saturation, enhancer, noise reduction |
| **Graphic EQ** | nine bands per channel, see [below](#graphic-eq) |
| **Inputs** (newer receivers) | 4K/8K signal format and HDCP per input |

<p><img src="images/guide/audio-settings.png" alt="Settings on the Audio device (example data)" width="400"></p>

On the receiver itself: Eco Mode, volume limit and scale, muting level, and **Power On Level**,
the receiver's own turn-on volume.

Some settings are only taken with a certain signal or sound mode. The
[limitations](LIMITATIONS.md#settings-that-need-a-condition) list them.

<details>
<summary>Details: settings that show up only when the receiver answers them</summary>

- Auto Standby, 12 V Triggers 1 to 3, Speaker Preset, Bluetooth Transmitter
- Dialogue Enhancer, Effect Speakers, Tactile Transducer (on/off, level, low-pass filter)
- IMAX (mode, audio settings, filters, subwoofer and its output)
- Auro-Matic 3D (preset, strength) and Auro-3D Mode
- Dirac Live filter slot
- On Marantz: M-DAX, DAC Filter, and Illumination

Their commands come from the `denonavr` library, M-DAX from Marantz's 2019 command list. A
Marantz AV 20 took most of them. Not confirmed on a receiver yet: the triggers, the Bluetooth
Transmitter, IMAX mode and subwoofer, Auro-3D Mode, and Effect Speakers.

- **Dirac Live** slots show the names of their filters once the receiver has sent them. Empty
  slots are left out.
- **A speaker preset** holds the whole speaker setup. When it changes, sizes, distances, levels,
  and crossovers are read again.

</details>

<details>
<summary>Details: ranges and choices</summary>

- Selects and numbers follow what the receiver lists. An AVR-X2600H has no *Manual* for MultEQ;
  8K resolution and Video Mode *Bypass* show up only where they exist.
- **ARC and eARC** are shown in Input Mode but cannot be chosen: the receiver switches to them by
  itself.
- **Bass and Treble** go from −6 to +6 dB on receivers that report no range, such as the AVR-X2000.
- **Effect Level** is 0–15. **Auro-Matic 3D Strength** takes the receiver's range (0–15 on an
  AVC-A10H, 1–16 on an AVR-X4300H), or 0–15.
- **Distances** are in the receiver's unit, meters or feet. They are unavailable while a Dirac Live
  filter is active, because the receiver then reports delays. An AVR-X2000 shows them only in the
  [setup report](ACTIONS.md#setup-report-denonavr_plussetup_report).
- **Subwoofer Level** is unavailable while the subwoofer switch is off in Stereo or Direct.
- **Subwoofers**: None, 1, 2; or None, 1 where the receiver answers only yes or no, such as the
  AVR-X2000 and AVR-X2600H.
- **Power On Level** is Last, Mute, or Level, with the level in dB beside it, up to the volume limit.
  Writing it has not been tried on a receiver yet.
- **HDMI settings the receiver grays out** (ARC while HDMI Control is off) refuse a change and say
  why. The attribute `settable` tells whether a change works now, `own_setting` what the receiver
  has stored.

</details>

<details>
<summary>Details: crossovers and full range</summary>

- The frequencies are Denon's fixed list, so they are a select. **Crossover Speaker Selection**
  chooses between one crossover for all and one per group.
- Receivers from about 2022 on, such as the AVR-X2800H, report no speaker size. They have *Full
  range* and 70 Hz as crossovers instead, and no Crossover Speaker Selection.
- *Full range* for the other groups may need the front speakers at *Full range*: so it is on an
  AVR-X3800H. A receiver that keeps its value shows it again.

</details>

<details>
<summary>Details: receivers with Web Control (AVC-X3800H, AVC-X3900H)</summary>

From LaserGuruGuy's recordings of an AVC-X3900H, not yet tried by this integration:

- **4K/8K signal format** and **HDCP** per input. An input the receiver grays out is shown, not
  changed.
- **Speaker layout** replaces Amp Assign. A new layout makes the receiver reset the speaker
  positions and front speaker A/B. So the select only prepares it (attribute `prepared`), and the
  button **Apply speaker layout** writes it.
- If the receiver reset something, a repair offers to put it back: the layout first, then the
  positions you have not changed since, then front speaker A/B.
- The repair keeps the state before the first change, also over a restart. It refuses when another
  speaker preset is active, or the layout was changed again.
- A layout the receiver does not show in time is an error, and the repair stays.
- **Speaker connection** sensors per position, and **Subwoofer mode** and **layout** (diagnostic, start
  disabled). The layout is known only in directional mode.

</details>

<a id="graphic-equalizer-card"></a>

### Graphic EQ

The entities start disabled. Show them under **Configure > Entities**.

1. Switch **MultEQ** off and the graphic EQ on (**Enabled**).
2. Choose **Speaker Selection** (L/R, Each, or All) and the **Channel**. Its curve is loaded.
3. Move the bands. Nothing is sent yet.
4. Press **Apply**. The whole curve goes to the receiver at once.

**Copy Curve** starts from the reference curve, **Default** sets the channel flat.

There is a [card with faders](AUTOMATIONS.md#graphic-equalizer-card) to copy.

## Signal and diagnostics

- **Decoder**, **Sample Rate**, **Audio Format**, **Input Signal**, **Mode Info**, **Sound Mode**,
  and **Source**
- **Input** and **Output resolution** and **HDR**, color space, color depth, and FRL rate (Video)
- **Input channels** and **Active speakers** (Audio), with the attributes `channels` and `layout`
  (`5.1.4`) for cards
- **Connectivity**: whether telnet is connected
- **Connection** (starts disabled): response time, and how often telnet dropped in the last day
- **Firmware**: shows under Settings > Updates when HEOS reports a new version. Install it on the
  receiver or in the HEOS app.

<p><img src="images/guide/video-sensors.png" alt="The video sensors (example data)" width="300"></p>

<details>
<summary>Details: where the values come from</summary>

- The video sensors and channels need the setup interface, so an AVR-X2000 has none. They are read at
  setup, with each poll, and a few seconds after an input, power, or signal change.
- Resolution and HDR also follow what the receiver sends over telnet (`SYSDVIN`, `SYSDVOUT`,
  `SSINFSIGHDR`), seen on an AVR-X2600H and an AVR-X2700H.
- **Connection** has the attributes `telnet`, `drops_24h`, `heos`, `web_interface`, `setup_port`,
  and `generation`. The same is in Settings > System > Repairs > ⋮ > System information. Neither
  holds an address, MAC, or serial number.
- **Firmware** is asked for twice a day. HEOS names no version, so the latest one reads "Newer version".
  The **Firmware update** sensor says the same and starts disabled.

</details>

## Buttons and remote that start disabled

- **Save Quick Select**: stores the current state in a preset, one button per preset.
- **Restart Network**: restarts the receiver's network module.
- **Remote**: the keys of the on-screen menu, see
  [Remote](ACTIONS.md#remote-remotesend_command).
