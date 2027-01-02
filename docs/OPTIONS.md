# Options

Every option, with its default and what it does. **Configure** on the
integration entry opens them. For pictures and what we recommend, see the
[user guide](USER_GUIDE.md#5-tailor-it-in-the-options).

<p><img src="images/guide/options-menu.png" alt="The options menu (example data)" width="440"></p>

| I want to | Menu entry |
|---|---|
| limit the volume, or set one for turning on | [Volume](#volume) |
| hide or rename inputs | [Sources](#sources) |
| link an Apple TV or Music Assistant | [Playback](#playback) |
| start a film with one choice | [Activities](#activities) |
| hide or rename sound modes | [Sound modes](#sound-modes) |
| have the sound mode follow the signal | [Sound by signal](#sound-by-signal) |
| keep lips and sound together with HDR, too | [Audio delay by picture](#audio-delay-by-picture) |
| keep it quiet at night or during a call | [Quiet mode](#quiet-mode) |
| fade out, or turn off an empty room | [Fade and turn off](#fade-and-turn-off) |
| show zone 2, or have the receiver follow the TV | [Zones and power](#zones-and-power) |
| show speaker, video, or EQ settings | [Entities](#entities) |
| free the control connection for another program | [Connection](#connection) |
| keep the receiver's settings, or go back to them | [Back up and restore](#back-up-and-restore) |

- The options change what Home Assistant shows and does, not the receiver.
  Only two entries change settings there: **Test the receiver**, which puts them
  back, and **Back up and restore**, after showing you what changes.
- Each step saves when you submit it.
- Under each menu entry you see how it is set now. *–* means that nothing is set, or not
  known.
- The menu offers only what works right now. **Sources**, **Sound modes**,
  **Sound by signal**, **Playback**, and **Activities** need what the receiver
  reported, now or at the last start.

## Volume

Per zone, in dB as the receiver shows it (0 dB is the reference). Works while
the receiver is off.

- **Maximum volume** (default: empty, no limit): Home Assistant never sets the
  zone louder. The receiver's own buttons and remote are not limited; for
  them, use its Volume Limit.
- **Turn-on volume** (default: empty): set when Home Assistant switches the
  zone on.
- **Volume step** (default: empty, the receiver's 0.5 dB): how far *volume up*
  and *down* go, 0.5 to 5 dB. Also for *turn up the volume* in Assist.
- **Largest jump up** (default: empty, no limit): a bigger jump rises as a ramp
  of 5 dB a second. Touch the volume to stop it.
- **Remember the volume per input** (default: off): each input gets back the
  volume it last played at.
- **Announcement volume** (main zone, default: empty, as it is): the volume
  announcements play at. Volume, input, and power are put back afterwards.
- **Chime before announcements** (main zone, default: off): two tones before
  the announcement, over HEOS.
- **Own chime (URL)** (default: empty): your own sound instead.
- **Volume scale of the official integration** (default: off; on after a move):
  0 % is −80 dB and 100 % is +20 dB, as in the official integration, so automations
  you bring from there stay as loud as before. Off, 0 to 100 % spans the receiver's own
  range. Switching it yourself changes how loud every percentage in your automations is.

<details>
<summary>Details: jumps, volume per input, chime</summary>

- **Largest jump up** covers the slider, automations, voice, AI agents, and Music Assistant. The volume down, single steps, the
  number in dB, the turn-on volume, and activities are set at once.
- **Remember the volume per input** sets the volume 1.5 seconds after the switch, and survives a restart. A volume set in between
  wins, and so do the turn-on volume and an activity's own volume.
- It does not remember a volume that holds only for a while: a duck, quiet mode, or an activity's highest volume.
- **The chime** comes from Home Assistant, so the receiver has to reach its local URL (Settings > System > Network). Your own
  chime plays for at most 10 seconds.
- Announcements through Music Assistant use its own chime.

</details>

## Zones and power

- **Zones shown** (default: all the receiver has): each zone gets its own
  device. Switch a zone off, and its device and entities go; switch it on again,
  and they come back.
- **Main zone off puts the receiver in standby** (default: off): turning the main
  zone off from Home Assistant turns the other zones off too.
- **Turn the receiver on for a setting** (default: off): changing a setting in
  standby turns the main zone on first. Without it, the setting says that the
  receiver is in standby.
- **Choose the input in standby** (default: off): choosing an input for the main
  zone does not turn it on. Quick selects and HEOS favorites still do.
- **Television** (default: empty): the TV on the main zone's HDMI output.
  *Why no sound?* then notices when the TV plays through its own speakers.
- **Input for the TV** (default: empty): the main zone turns on and goes to this
  input when the TV turns on, and turns off with it. Music on another input
  keeps playing.

<details>
<summary>Details: standby, television</summary>

- **Turn the receiver on for a setting** covers selects, switches, and numbers of the main zone, except speaker setup, the graphic
  EQ, and video setup.
- **Choose the input in standby** is confirmed on an AVR-X2700H only.
- **An LG webOS TV** can be switched back to the receiver's sound (ARC) by *Why no sound?*. Other TVs do not say where their sound
  goes. If TV Audio comes over an optical cable, use the TV's menu instead: the button would choose ARC.
- **Input for the TV** leaves other zones playing, unless **Main zone off puts the receiver in standby** is on. It reacts only when the TV is switched, not when it appears at a start, comes back from *unavailable*, or
  during an announcement.
- A receiver with one zone has no **Zones shown**.

</details>

## Fade and turn off

Per zone. Empty means off.

- **Fade out before off** (default: empty): seconds the volume falls, by 40 dB,
  before the zone turns off.
- **Fade out before the sleep timer** (main zone and zone 2, default: empty): the
  same, so that it ends when the receiver's sleep timer runs out.
- **Off when the room is empty** (default: empty): the sensors of the room. When
  none has seen anyone for long enough, the zone turns off.
- **Minutes the room is empty** (default: 15): how long that is.

<details>
<summary>Details: what stops a fade, what counts as empty</summary>

- **To keep the zone on during a fade**, touch the volume, switch the zone on, choose a source, or play something.
- **An announcement during a fade** switches the zone off at once, plays, and leaves it off.
- **No fade** when you switch off at the receiver, with its remote, or with the *Remote* or *Music* entity.
- **After a fade**, the next start brings back the volume from before, unless a turn-on volume or the receiver's Power On Level
  sets another.
- **The sleep timer fade** goes by the minutes the receiver reports. Whether every receiver does is not confirmed.
- **The room** takes occupancy, motion, and presence sensors, helpers, and switches. An unavailable sensor counts as someone there.
  A change of volume or input, or a restart, starts the wait over.

</details>

## Quiet mode

A lower limit and clearer speech while someone sleeps or is on the phone.

- **Zones** (default: none): where it holds. Without one, there is no **Quiet
  mode** switch.
- **On while any of these is on** (default: empty): for example a child's room,
  a call, a schedule, or a night helper.
- **Limit while on** (default: −30 dB): no volume above it. A louder zone is
  brought down, also when someone turns the knob on the receiver.
- **Speech clarity on while on** (default: off): for receivers that have it.

<details>
<summary>Details: switching it by hand, and the end</summary>

- The **Quiet mode** switch turns it on by hand, also by voice with an alias such as *night mode*. It then stays on over a restart.
- You cannot turn it off while one of the entities is on. The error names them, and the attributes `manual` and `held_by` say why
  it is on.
- When it ends, the volume stays where it is. Speech clarity goes off if quiet mode switched it on.

</details>

## Sources

- **Sources shown** (default: all; for zone 2 see below): which inputs each zone
  offers. In the next step you can give each a name.
- **Quick selects and favorites in the source menu** (default: on): adds the quick
  selects, favorite stations, and HEOS favorites after the inputs.

Names and hidden inputs set on the receiver are taken over already. This narrows
down and renames on top.

<details>
<summary>Details: zone 2, names, favorites</summary>

- **Zone 2** starts without HDMI inputs when the receiver reports no HDMI for it, because smaller receivers play none there. An
  input it does not switch to within ten seconds leaves its list, too. You can put both back here.
- **Select all**, and inputs the receiver gains later show up too.
- **Renamed inputs** can still be chosen by the receiver's name or code (`AUX2`), so older automations keep working. Each name can
  be used once.
- **Inputs without a name** get a readable one, such as *Network*, *Tuner*, or *Internet Radio*.
- **Favorite stations** (*Favorite Station 1* to *4*) are on receivers from 2012 to 2014.

</details>

## Sound modes

- **Sound modes shown** (default: all): which modes the main zone's player offers.
  In the next step you can give each a name.
- **Readable names** (default: on): *Dolby Surround* instead of the receiver's
  *Dolby Audio - DD + DSur*.

The receiver offers only the modes that fit the current signal. The mode that is
on is always shown.

<details>
<summary>Details: how names are shortened</summary>

| The receiver says | You see |
|---|---|
| `Multi In + Neural:X` | *DTS Neural:X* |
| `Dolby Audio - DD+` | *Dolby Digital Plus* |
| `PURE DIRECT` | *Pure Direct* |
| `DTS:X`, `7CH STEREO` | the same |

- Two modes that would get the same short name keep the receiver's. A name you set wins.
- The receiver's names still work to choose a mode, in any case.
- The **Sound Mode** select offers the modes of the current group, the media player all.

</details>

## Sound by signal

A sound mode for each kind of signal in the main zone. When the kind changes, the
main zone switches; a mode you choose by hand holds until the next change.

- **Stereo** (default: empty): two channels, such as PCM, analog, and streaming.
- **Multichannel** (default: empty): more than two channels, or Dolby or DTS without Atmos or DTS:X.
- **Dolby Atmos** (default: empty)
- **DTS:X** (default: empty)
- **Not on these inputs** (default: none): for example a turntable.

<details>
<summary>Details: what counts as a change</summary>

- A pause, or an input without a signal, is no change.
- Nothing switches while the main zone is off, during an announcement or the receiver test, and for 30 seconds after an activity
  set its own sound mode.
- Dolby Digital 2.0 from a TV is stereo.
- How receivers name Atmos and DTS:X is not confirmed yet. The kind comes from the decoder (`SYSDA`), then the input channels
  of the setup interface, then the audio format (`SSINFAISFOR`).

</details>

## Audio delay by picture

Many TVs need longer for HDR than for SDR, so one delay does not fit every film. Set one for each kind of picture,
and the main zone gets it when another kind of picture or another input plays. A delay you set by hand holds until
the next change. The page shows on receivers that have an audio delay and report HDR.

- **SDR** (default: empty): a picture without HDR.
- **HDR** (default: empty): HDR10, HDR10+, or HLG.
- **Dolby Vision** (default: empty)
- **Not on these inputs** (default: none): for example a game console.

<details>
<summary>Details: what counts as a change</summary>

- Fill in all kinds you watch. An empty one leaves the delay of the picture before.
- A new picture has to last two seconds. A pause, or an input without a picture, is no change.
- After a change of input it can take about five seconds, until the receiver has told the new input's picture.
- While the main zone is off, and during an announcement, a restore, or the receiver test, the delay waits. The picture
  gets it afterwards.
- An activity's own delay wins for 30 seconds after the activity starts. A later change of picture sets the picture's delay.
- It needs the control connection. With **HTTP only**, the page does not show, and while the connection is down nothing
  changes.
- What plays while Home Assistant starts or the integration reloads is no change, so a delay set by hand stays.
- With Auto Lip Sync on, the receiver may correct the audio delay itself.
- How receivers name Dolby Vision is not confirmed yet; HDR10 is (`SSINFSIGHDR` and the setup interface).

</details>

## Playback

**Link a player to an input** connects the device on an input, such as an Apple TV
or Chromecast, with the receiver's player. Every zone that plays the input then
shows its title, cover, and position.

Play, pause, and skip go to the device. Power, volume, and input stay with the receiver.

- **Media player** (default: empty): the device's player. Clear it to unlink.
- **Main zone switches to this input when the player starts** (default: off): it
  turns on if needed.
- **Switch the player on and off with the input** (default: off): for a streamer that
  should wake with the receiver.
- **Turn off after this many minutes without playing** (default: empty, never; up to
  240): turns off a zone that is still on the input.
- **Keep the player at full volume** (default: off): you set the volume on the
  receiver. Not for a TV or another device with its own speakers.

**How playback is shown** has two options for all inputs:

- **Pause the linked player when the zone is switched off** (default: on): so it does
  not play on to a receiver that is off.
- **Playing or idle by the input signal** (default: off, experimental): shows
  *Playing* or *Idle* on inputs without a linked player.

<details>
<summary>Details: which players you can link</summary>

- Every input but the tuner takes a player. The network input takes [Music Assistant's](MUSIC_ASSISTANT.md).
- The receiver's own players are not offered, nor Music Assistant players made of them.
- A player is suggested for an input named after its device (*Apple TV*).
- While the player on a network input is idle, the receiver's own title and controls come back.
- A player with a media browser is a folder in the zone's browser, and one that can search is found by voice.
- A renamed player stays linked. One that is gone raises a [repair](TROUBLESHOOTING.md#linked-media-player-not-found).
- The attribute `linked_player` names it.

</details>

<details>
<summary>Details: when the main zone switches to the input</summary>

- A start counts after 3 seconds of playing, so a chime does not switch the receiver.
- Nothing happens while a zone already plays the input, or when the player only comes back from *unavailable*.
- A second player that starts within 5 seconds is paused, so two players do not take turns.
- **Once one input has this on**, the player left behind is paused when the main zone moves to another linked input, also by hand
  or remote. A player that zone 2 plays goes on.
- The logbook names the player, and [an event](AUTOMATIONS.md#event-input-followed) tells automations.

</details>

<details>
<summary>Details: on and off, idle, full volume, pause</summary>

- **On and off with the input:** the player goes off when every zone that played it is off. Moving to another input leaves it on.
  Nothing is switched at a start of Home Assistant or during an announcement.
- **Minutes without playing** counts while the player is paused, idle, off, or in standby. A TV that reports just *on* counts as in
  use, and an unavailable player starts no wait. A change of the volume or a restart starts it over.
- **Full volume** also unmutes, and is set again whenever the player's volume changes.
- **Pause when switched off** needs a switch-off from Home Assistant, not at the receiver. A player that another zone plays goes on.
- **By the input signal** is not yet tried on a receiver, and an HDMI device in its menu often sends a signal, too
  (`SSINFAISFSV`).

</details>

## Activities

An activity sets a zone up in one go. Choose **New activity**, or **Change or delete an
activity**: first the name and zone, then the rest. What you leave empty stays as it is.

- **Name**, **Zone**, and **Input** (needed): the name is what you choose, say, or use in
  an automation.
- **Sound mode** (main zone, default: empty)
- **Volume** (default: empty, the turn-on volume or as it is): in dB, kept below the
  zone's maximum volume.
- **Highest volume while it runs** (default: empty): a limit until the zone turns off,
  leaves the input, or starts another activity.
- **HDMI output** (main zone, default: empty): Auto, Monitor 1, or Monitor 2.
- **Audio delay** (main zone, default: empty): in ms, for lip sync. A later change of picture replaces it where
  [Audio delay by picture](#audio-delay-by-picture) is set.
- **Speech clarity** (main zone, default: leave it as it is)
- **Switch on the linked player** (default: off): the streaming box on the input.
- **Also switch on** (default: empty): one more device, such as the TV.

<details>
<summary>Details: order, limits, lip sync</summary>

- **The order:** zone on, input, sound mode, HDMI output, audio delay, volume, speech clarity, and then the devices.
- **Highest volume** also brings the zone down when someone turns the knob. An announcement or a restart does not end it.
- With Auto Lip Sync on, the receiver may correct the audio delay itself.
- Case and spaces in names do not matter. Each name can be used once.
- A zone has its **Activity** select as long as it has an activity.

</details>

## Entities

A switch per group of entities that start hidden, with how many it holds: **Audio**,
**Speakers**, **Video and picture**, **Graphic EQ**, **Zones**, **Receiver**, and
**Diagnostics** (default: all off). They appear within half a minute.

- An entity you enabled or disabled yourself stays as it is.
- Speaker entities of channels the receiver does not have stay hidden.
- Switching a group off hides only what it showed.

## Connection

A change restarts the integration. Works while the receiver is off.

- **Check interval** (default: 60 seconds; 30 to 600): how often the receiver is checked
  over HTTP. Changes arrive at once over telnet anyway. While telnet is down, the check
  runs every 10 seconds.
- **Now playing over HEOS** (default: on): title, cover, and controls of network sources.
  Turn it off only if another program needs the HEOS connection.
- **HTTP only** (default: off): never opens the telnet connection, for a receiver whose
  one connection another program keeps. Fewer settings work.
- **Read setup settings every** (default: 15 minutes): the graphic EQ, video setup, and
  amp assign, to notice changes made in the receiver's menu. 0 reads them only when the
  connection comes up and after a change from Home Assistant.

<details>
<summary>Details: what works with HTTP only</summary>

- Power, volume, mute, source, and the settings the receiver gives over HTTP work. Changes made on the receiver show within 10
  seconds.
- Everything else is unavailable, and signal information and setup settings are not read again by themselves.
- The receiver test needs telnet.

</details>

## Back up and restore

Keeps the receiver's settings in Home Assistant, to go back to them after trying
something out or after a reset. Needs the control connection and the main zone on.

<p><img src="images/guide/options-backup.png" alt="What a backup would change, on a phone, light and dark (example data)" width="560"></p>

- **Make a backup** reads the settings and keeps them under a name. The receiver does
  not change.
- **Restore a backup** first compares, then shows how many settings change, each with its
  old and new value. Untick what should stay. What cannot be restored comes first, with
  the reason, and wants a confirmation of its own.
- Before anything is written, the settings of now are backed up as *Before restoring*. To
  go back, restore that one. The last three are kept; your own stay until you delete them.
- The sound can drop out for a moment. Closing the window does not stop the writing.

| | In the backup | Restored |
|---|---|---|
| Sound: tone, levels, Audyssey, surround settings | yes | yes, on the input it was made on |
| Speakers: size, crossover, distance, channel trims, LPF for LFE | yes | yes |
| Graphic EQ: on or off, and the curves of the current speaker selection | yes | yes, while it is on |
| Measured levels, speaker layout, Amp Assign, whether a speaker is there | yes | no, shown to set yourself |
| Names of inputs and quick selects, hidden inputs | yes | no, shown to set yourself |
| What a quick select holds, volume, input, sound mode, video, zone settings | no | no |

<details>
<summary>Details: why some settings wait or stay</summary>

- **Another input**: some receivers keep sound settings per input, and which ones is not
  documented. To not change another input's settings, they are written only while the input of the
  backup is chosen.
- **Another speaker preset**: sound and speaker settings are written only with the
  speaker preset of the backup.
- **Not taken now**: a setting the receiver does not report, or keeps in its [present
  state](LIMITATIONS.md#settings-that-need-a-condition), is not written.
- **Speech clarity**: a backup made while it is on holds its raised values, not your usual ones.
  Switch it off first; quiet mode and activities can switch it on.
- If the input or the speaker preset changes before the writing starts, nothing is written. If it
  changes while it writes, or the receiver turns off, the writing stops there, and the rest is listed.
- The order follows what the receiver needs: bass, for example, is written before Dynamic EQ is
  switched on. At the end everything is read again. What did not arrive is written once more, and
  what is still not as in the backup is listed, also a setting that changed along with another.
- The Audyssey or Dirac measurement itself cannot be read, so it is not in the backup.
- The backups are part of Home Assistant's own backup, and are deleted with the integration entry.

</details>
