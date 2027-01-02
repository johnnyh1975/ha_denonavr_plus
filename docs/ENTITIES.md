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

- A sub-device moves with the receiver, unless you give it a room of its own.
- When a zone's name on the receiver (Zone Rename) matches a room in Home Assistant, the zone goes there once. Case, spaces, and
  umlauts do not matter.
- **Firmware** includes the DTS decoder's version where it is reported: `3.139.174 (DTS 4.30.10.15)`. The hardware is the HEOS
  network module, and the model ID, such as `CommApiVers 0301`, names the [generation](COMPATIBILITY.md#generations).

</details>

## Enabled and disabled entities

A receiver has well over a hundred settings, so only what you change while listening
starts enabled:

- the media players, volumes in dB, activities, and sound mode selects
- quick selects, and the main zone's quick select buttons
- tone, Dynamic EQ, Dynamic Volume, Dynamic Compression, MultEQ, and Cinema EQ
- center level, dialog control, subwoofer on/off, and subwoofer level
- All Zone Stereo, sleep timer, and dimmer
- source of each zone, decoder, connectivity, problem, input resolution, and HDR

Everything else starts disabled, such as speaker and video setup, the graphic EQ, and the
sensors that change with every track and would fill the history.

**To show more**, enable a single entity on its device page (*+N disabled entities*), or a
whole group under **Configure > Entities**. Home Assistant keeps your choice.

<details>
<summary>Details: channel levels follow the speakers</summary>

- The Speakers group shows the levels of the speakers the receiver has. Remove one there, and its level is disabled here.
- A level you disabled yourself stays disabled.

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

- **With HEOS**, the main zone plays any URL and Home Assistant's media sources (not tried on a receiver yet). Other zones hear it
  when they join the main zone.
- **Albums and playlists** play as a whole: now, next, at the end, or replacing the queue (`enqueue` of `play_media`).
- **By name:** `play_media` takes a favorite, a quick select, or a tuner preset, for example `media_content_type: favorite` and
  `media_content_id: Bayern 3`, or `tuner_preset/01`.
- **Favorites** need the receiver signed in to a HEOS account, which the HEOS app normally has done.
- **Attributes:** `app_name` is the HEOS service, such as TuneIn, and `media_channel` the station.
- **A zone in standby** turns on when you choose an input, a sound mode, or something to play.

</details>

<details>
<summary>Details: tuner, zones, and buttons</summary>

- On DAB, the program type stands in for the artist, and the ensemble for the album.
- Play, pause, and skip show only while a network source or linked player plays. The tuner has skip only.
- What HEOS or the network plays shows only on a network source or Bluetooth, also in zone 2 when it follows
  the main zone. On another input the player is *on*, even if HEOS plays on unheard. The main zone then offers
  stop, unless another zone listens. *Playing* and *idle* there come from a
  linked player or from [the input signal](OPTIONS.md#playback).
- Leaving a group keeps the current input. Only the main zone leads.

</details>

<details>
<summary>Details: announcements</summary>

- They come from text to speech (`tts.speak`) and voice assistants. `extra: {volume: 0.5}` sets the volume for one call.
- HEOS music that played before does not resume.
- Without HEOS, they play through the linked [Music Assistant](MUSIC_ASSISTANT.md#announcements) player, whose own music goes on
  afterwards. Not yet tried on a receiver.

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
- **Favorites** (sensor, starts disabled): how many HEOS favorites and quick selects there are,
  with their names as attributes.

### Zone 2 and zone 3

- Sleep timer, front levels, quick selects, auto standby, HDMI audio, and volume limit,
  where the receiver answers them.
- On larger models also bass, treble, high-pass filter, and stereo or mono. These start
  disabled.

<details>
<summary>Details: activity sensor, speech clarity, all zones</summary>

- **The Activity sensor** goes by the linked player's media type, then by the input: tuner and HEOS stations are *radio*, network
  inputs *music*, disc players *film*. A renamed input keeps its meaning.
- **The Activity select** survives a restart while the zone is still on the input.
- **Speech clarity** sets the Dialogue Enhancer to medium, or raises the center level by 3 dB where there is none. It also sets
  Dynamic Volume to medium where that was off. If the receiver refuses a step, the switch stays on: switch on again to try the rest.
- **Mute all zones** and **All zones off** use each zone's own player, so limits and fades apply. If one fails, the others still
  follow.

</details>

<details>
<summary>Details: sound modes, tuner presets, Music plays in</summary>

- **Tuner presets** are 01–56 or A1–G8. Where the receiver names them, the option includes the name (`01 MNM`) and changes with the
  station. In automations, play `tuner_preset/01` instead.
- **Music plays in**: changing it while music plays moves the music. With all zones, the volume shows the main zone's and moves every
  zone by as much.
- **Network Music** and **Music plays in** start disabled and show up once a player is linked to the network input.
- **Modes with an upmixer** (*Dolby Audio - DD + DSur*) have no command on some receivers, such as the AVR-X2600H. They are picked by
  their number in the receiver's list, or by stepping through the modes.

</details>

## Settings on the sub-devices

| Device | What is there |
|---|---|
| **Audio** | tone, Audyssey (MultEQ, Dynamic EQ, Dynamic Volume, LFC), Dynamic Compression, Dialog Control, center and subwoofer level, LFE, audio delay, restorer or M-DAX, Input Mode, Source Level |
| **Speakers** | a level and distance per speaker, crossovers, sizes, subwoofers, Front Speaker, Amp Assign or speaker layout, Reset Channel Levels |
| **Video** | HDMI output and audio, resolution, i/p scaler, video mode, aspect ratio, HDMI setup (CEC, ARC, pass-through), on-screen display, 4K format |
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
- Dialogue Enhancer, Effect Speakers, Tactile Transducer
- IMAX, Auro-Matic 3D, Auro-3D Mode
- Dirac Live filter slot, with the names of the filters
- On Marantz: M-DAX, DAC Filter, and Illumination

Their commands come from the `denonavr` library, M-DAX from Marantz's 2019 command list. A Marantz AV 20 took most of them. The
[limitations](LIMITATIONS.md#not-tried-on-a-receiver-yet) say which nobody has confirmed.

**A speaker preset** holds the whole speaker setup. When it changes, sizes, distances, levels, and crossovers are read again.

</details>

<details>
<summary>Details: ranges and choices</summary>

- Selects and numbers follow what the receiver lists, so choices differ by model.
- **ARC and eARC** are shown in Input Mode but cannot be chosen: the receiver switches to them by itself.
- **Bass and Treble** go from −6 to +6 dB on receivers that report no range, such as the AVR-X2000.
- **Effect Level** is 0–15. **Auro-Matic 3D Strength** takes the receiver's range, or 0–15.
- **Distances** are in the receiver's unit. They are unavailable while a Dirac Live filter is active. An AVR-X2000 shows them only
  in the [setup report](ACTIONS.md#setup-report-denonavr_plussetup_report).
- **Center Level Adjust** (receivers up to 2015) and **Subwoofer Level Adjust** switch the levels on and off, on receivers that
  report them. They start disabled. While one is off, the receiver keeps showing the stored level but does not apply it. Setting
  a level switches it on.
- **Subwoofer Level** is unavailable while the subwoofer switch is off in Stereo or Direct.
- **Source Level** (−12 to +12 dB) evens out an input that plays louder or quieter than the others. It belongs to the input the main zone
  plays, so it changes with the input. It is unavailable on inputs that have a level each for analog and digital.
- **i/p Scaler** (starts disabled) lets the receiver scale the picture itself, such as 1080p to 4K. The choices differ by model: on and
  off, or only for HDMI or analog inputs. It belongs to the input the main zone plays, so it changes with the input.
  The HDMI resolution may only count while it is on.
- **Power On Level** is Last, Mute, or Level, with the level in dB beside it.
- **HDMI settings the receiver grays out** (ARC while HDMI Control is off) refuse a change and say why. The attribute `settable`
  tells whether a change works now, `own_setting` what the receiver has stored.

</details>

<details>
<summary>Details: crossovers and full range</summary>

- **Crossover Speaker Selection** chooses between one crossover for all and one per group.
- **Receivers from about 2022 on**, such as the AVR-X2800H, report no speaker size. They have *Full range* and 70 Hz as crossovers
  instead. On an AVR-X3800H, other groups take *Full range* only when the front speakers have it.

</details>

<details>
<summary>Details: receivers with Web Control (AVC-X3800H, AVC-X3900H)</summary>

From LaserGuruGuy's recordings of an AVC-X3900H, not yet tried by this integration:

- **4K/8K signal format** and **HDCP** per input.
- **Speaker layout** replaces Amp Assign. The select only prepares a layout (attribute `prepared`), and the button **Apply speaker
  layout** writes it, because the receiver then resets the speaker positions and front speaker A/B.
- **A repair offers to put back** what the receiver reset. It keeps the state before the first change, also over a restart, and
  refuses when another speaker preset is active or the layout was changed again.
- **Speaker connection** sensors per position, and **Subwoofer mode** and **layout** (start disabled).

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
  (`5.1.4`) for cards. They follow a change after a few seconds. A receiver that does not tell its channels gets neither: both are
  left out from the next start on, once it has refused them a few times. If you had enabled one, delete the unavailable
  entity in its settings
- **Connectivity**: whether telnet is connected
- **Problem**: on while the control connection does not work or keeps breaking, or after settings were reset. For
  [a message to your phone](AUTOMATIONS.md#a-message-when-something-is-wrong)
- **Connection** (starts disabled): response time, and how often telnet dropped in the last day
- **Network Control** (starts disabled): whether the receiver stays on the network in standby. Set to *off in standby*, Home
  Assistant cannot switch it on; change it in the receiver's menu
- **Firmware**: shows under Settings > Updates when HEOS reports a new version. Install it on the
  receiver or in the HEOS app.

<p><img src="images/guide/video-sensors.png" alt="The video sensors (example data)" width="300"></p>

<details>
<summary>Details: where the values come from</summary>

- The video sensors and channels need the setup interface, so an AVR-X2000 has none. They are read at setup, with each poll, and a few
  seconds after a change.
- **Connection** has the attributes `telnet`, `drops_24h`, `heos`, `web_interface`, `setup_port`, and `generation`. The same is in
  Settings > System > Repairs > ⋮ > System information, without address, MAC, or serial number.
- **Problem** is on while one of four [repairs](TROUBLESHOOTING.md) is open. Its attribute `problems` lists them:
  - `telnet_unavailable`: the receiver does not accept a control connection, for 5 minutes or more
  - `telnet_unstable`: the control connection keeps breaking
  - `setup_changed`: the setup changed while Home Assistant was not watching
  - `speaker_layout_changed`: a new speaker layout reset other settings
- **Problem** goes off when the repair is solved or ignored. *Setup changed* also goes away when Home Assistant restarts.
  A receiver that does not answer at all is no problem here, because it may just be off: use **Connectivity** for that.
- **Firmware** is asked for twice a day. HEOS names no version, so the latest one reads "Newer version".

</details>

## Buttons and remote that start disabled

- **Save Quick Select**: stores the current state in a preset, one button per preset.
- **Restart Network**: restarts the receiver's network module.
- **Remote**: the keys of the on-screen menu, see
  [Remote](ACTIONS.md#remote-remotesend_command).
