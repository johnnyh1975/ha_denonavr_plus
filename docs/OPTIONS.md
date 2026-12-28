# Options

Every option, with its default and what it does. **Configure** on the
integration entry opens them. For pictures and what we recommend, see the
[user guide](USER_GUIDE.md#5-tailor-it-in-the-options).

<p><img src="images/guide/options-menu.png" alt="The options menu (example data)" width="440"></p>

| I want to | Menu entry |
|---|---|
| limit the volume, or set one for turning on | [Volume](#volume) |
| show zone 2, or have the receiver follow the TV | [Zones and power](#zones-and-power) |
| fade out, or turn off an empty room | [Fade and turn off](#fade-and-turn-off) |
| keep it quiet at night or during a call | [Quiet mode](#quiet-mode) |
| hide or rename inputs | [Sources](#sources) |
| hide or rename sound modes | [Sound modes](#sound-modes) |
| have the sound mode follow the signal | [Sound by signal](#sound-by-signal) |
| link an Apple TV or Music Assistant | [Playback](#playback) |
| start a film with one choice | [Activities](#activities) |
| show speaker, video, or EQ settings | [Entities](#entities) |
| free the control connection for another program | [Connection](#connection) |

- The options change what Home Assistant shows and does, not the receiver.
  Only **Test the receiver** changes settings there, and puts them back.
- Each step saves when you submit it.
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
  announcements play at.
- **Chime before announcements** (main zone, default: off): two tones before
  the announcement, over HEOS.
- **Own chime (URL)** (default: empty): your own sound instead.
- **Volume scale of the official integration** (default: off; on after a move):
  0 % is −80 dB and 100 % is +20 dB, so `volume_set` in automations stays as
  loud as before. Off, 0 to 100 % spans the receiver's own range.

<details>
<summary>Details: jumps, volume per input, chime</summary>

- **Largest jump up** covers `media_player.volume_set`: the slider,
  automations, voice, AI agents, and Music Assistant. Volume down, single
  steps, the volume number in dB, the turn-on volume, and activities go at once.
- **Remember the volume per input** sets the volume 1.5 seconds after the
  switch, within the zone's limit. If something else set the volume in between,
  that volume stands and is remembered.
- An input chosen while the zone turns on keeps the turn-on volume.
- An announcement, zone 2 following the main zone, and an activity with its own
  volume change nothing.
- A volume that holds only for a while (duck, quiet mode, an activity's highest
  volume) is not remembered.
- The volumes per input survive a restart.
- **The chime** is served at `/denonavr_plus/chime.wav`. The receiver has to
  reach Home Assistant's local URL (Settings > System > Network).
- The announcement waits at most 10 seconds for your own chime, and at most 5
  seconds for one that does not start.
- Announcements through Music Assistant use Music Assistant's own chime.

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

- **Turn the receiver on for a setting** covers selects, switches, and numbers of
  the main zone. It waits a few seconds until the receiver has started. A value
  the receiver already has turns nothing on.
- Speaker sizes, distances, crossovers, channel levels, the graphic EQ, and the
  video setup do not turn it on. They go over the setup interface.
- **Choose the input in standby** is confirmed on an AVR-X2700H only.
- **An LG webOS TV** can be switched back to the receiver's sound (ARC) by the
  *Why no sound?* button. Other TVs do not report where their sound goes. If TV
  Audio comes over an optical cable, leave this to the TV's menu: the button
  would choose ARC.
- Only a switch of the TV counts. A TV that appears as Home Assistant starts,
  comes back from *unavailable*, or switches during an announcement changes
  nothing.
- **Input for the TV** uses the main zone's own actions, so the turn-on volume
  applies and the logbook names the TV.
- A receiver with one zone does not show **Zones shown**.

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

- **To keep the zone on during a fade**, touch the volume, switch the zone on,
  choose a source, play something, or switch **Music** on.
- Turning the zone off again goes on from where the fade is. A duck during a
  fade is skipped.
- **An announcement during a fade** switches the zone off at once and plays.
  Afterwards the zone is off again.
- **No fade** when you switch off at the receiver, with its remote, with the
  *Remote* entity, or with the *Music* switch.
- **After a fade**, the next start brings back the volume from before, within the
  zone's limit. A turn-on volume, the receiver's Power On Level, or a hand on the
  knob wins. This holds over a restart.
- A restart of Home Assistant during a fade stops it. The zone stays on at the
  volume it had reached.
- **The sleep timer fade** counts from each report of the timer and runs once per
  timer. Whether every receiver reports the minutes left is not confirmed; one
  that does not fades later, not earlier.
- While a fade or a wake-up runs, the volume per input is neither set nor
  remembered.
- **The room**: occupancy, motion, or presence sensors, helpers, and switches. A
  sensor that is unavailable counts as someone there. A change of volume or input
  starts the wait over, and so does a restart.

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

- The **Quiet mode** switch turns it on by hand, also by voice with an alias such
  as *night mode*. Switched on by hand, it stays on over a restart.
- Its attributes `manual` and `held_by` say why it is on.
- You cannot turn it off while one of the entities is on. The error names them.
- When it ends, the volume stays where it is. Speech clarity goes off if quiet
  mode switched it on.
- Settings kept in the receiver, such as its Power On Level, are not limited.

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

- **Zone 2** starts without the HDMI inputs when the receiver reports no HDMI for
  zone 2, because smaller receivers play none there. That covers CBL/SAT, DVD,
  Blu-ray, Game, Media Player, AUX1, AUX2, and 8K.
- An input zone 2 does not switch to within ten seconds leaves its list. You can
  put it back here.
- **Select all**, and inputs the receiver gains later show up too.
- **Renamed inputs** can still be chosen by the receiver's name or code
  (`AUX2`), so older automations keep working. A name given here must be unique.
- **Inputs without a name** get a readable one: *Network*, *Tuner*, *Internet
  Radio*, *Media Server*, *iPod/USB*.
- Names that HDMI devices give themselves over CEC are not inputs and stay out.
- An input the receiver no longer offers stays stored for when it comes back.
- **Favorite stations** (*Favorite Station 1* to *4*) are on receivers from 2012 to
  2014.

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

- A mode with an upmixer shows the upmixer: `Multi In + Neural:X` is *DTS
  Neural:X*, and so is `DOLBY D+NEURAL:X`.
- Dolby formats are spelled out: `Dolby Audio - DD+` is *Dolby Digital Plus*.
- Names in capitals, as on an AVR-X2000, are written as words: `PURE DIRECT` is
  *Pure Direct*.
- Other names with a digit or a sign (`DTS:X`, `7CH STEREO`) stay as they are.
- Two modes that would get the same short name keep the receiver's names. A name
  you set wins.
- The receiver's names still work to choose a mode, in any case.
- The **Sound Mode** select offers the modes of the current group. The media
  player takes every mode the receiver has listed.

</details>

## Sound by signal

A sound mode for each kind of signal in the main zone. When the kind changes, the
main zone switches; a mode you choose by hand holds until the next change.

- **Stereo** (default: empty): two channels, such as PCM, analog, and streaming.
- **Multichannel** (default: empty): more than two channels.
- **Dolby Atmos** (default: empty)
- **DTS:X** (default: empty)
- **Not on these inputs** (default: none): for example a turntable.

<details>
<summary>Details: what counts as a change</summary>

- A pause or an input switch without a signal ends no kind. The same kind after it
  is no change.
- Nothing changes while the main zone is off, during an announcement or the
  receiver test, until a start has settled, and for 30 seconds after an activity
  set its own sound mode.
- The kind comes from the decoder the receiver reports (`SYSDA`), then the input
  channels from the setup interface, then the audio format (`SSINFAISFOR`). Dolby
  Digital 2.0 from a TV is stereo.
- When a new channel layout (`OPINFINS`) comes without the format, the format is
  asked again.
- How receivers name Atmos and DTS:X is not confirmed yet.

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

- Every input but the tuner takes a player. The network input takes
  [Music Assistant's](MUSIC_ASSISTANT.md), without the full volume option.
- The receiver's own players are not offered, nor Music Assistant players made of
  them. Play would go back and forth.
- A player is suggested for an input renamed after its device (*Apple TV*), and for
  the network input when one Music Assistant player has the receiver's name.
- On receivers that list their network services one by one, each counts as a network
  input. While the linked player is idle, the receiver's own title and controls come
  back there.
- A linked player with a media browser is a folder in the zone's browser. One that can
  search is searched by Assist too. Playing from either switches the zone to its input.
- The attribute `linked_player` names the player.
- A renamed player stays linked. One that is gone raises the repair *Linked media
  player not found*.

</details>

<details>
<summary>Details: when the main zone switches to the input</summary>

- A start counts after 3 seconds of playing, so a chime or a doorbell does not switch
  the receiver.
- Nothing happens while a zone already plays the input, when the player comes back from
  *unavailable*, or when it already plays as Home Assistant starts.
- A second player that starts within 5 seconds is paused, so two players do not take
  turns.
- The turn-on volume and the limit apply. The logbook names the player, and
  [an event](AUTOMATIONS.md#event-input-followed) tells automations.
- **Once one input has this on**, linked players that no zone plays are paused when the
  main zone moves to another linked input, by hand or remote too. A player that
  zone 2 plays keeps playing.
- Nothing is paused when the main zone goes to an input without a linked player, only
  turns on, or first reports after a start.
- On a switch from standby, the pause comes once the zone is on the new input.

</details>

<details>
<summary>Details: on and off, idle, full volume, pause</summary>

- **On and off with the input**: on when a zone switches to the input or turns on with
  it, off when every zone that played it is off. Moving to another input leaves the
  player on.
- It is not switched after a start of Home Assistant, nor during an announcement, and only
  if the player can be switched.
- **Minutes without playing** counts while the player is paused, idle, off, or in
  standby. A TV that reports just *on* counts as in use. Playing again, a change of the
  volume, or a new time starts the wait over; a restart does too. An unavailable player
  starts no wait.
- **Full volume** sets 100 % and unmutes when a zone switches to the input and whenever
  the player's volume changes. A player that refuses is left alone until its volume
  changes again.
- **Pause when switched off** needs a switch-off from Home Assistant, not at the receiver.
  It pauses only a player that plays, and not while another zone plays the same input.
- A player that cannot pause is stopped. With **Main zone off puts the receiver in
  standby**, every zone that was on is covered.
- **By the input signal** uses what the receiver reports for the main zone's input
  (`SSINFAISFSV`). Network sources, the tuner, and linked players keep their own state.
  Not yet tried on a receiver, and an HDMI device in its menu often sends a signal too.

</details>

## Activities

An activity sets a zone up in one go. Choose **New activity**, or **Change or delete an
activity**: first the name and zone, then the rest. What you leave empty stays as it is.

- **Name**, **Zone**, and **Input** (needed): the name is what you choose, say, or use in
  an automation.
- **Sound mode** (main zone, default: empty)
- **Volume** (default: empty): in dB, kept below the zone's maximum volume.
- **Highest volume while it runs** (default: empty): a limit until the zone turns off,
  leaves the input, or starts another activity.
- **HDMI output** (main zone, default: empty): Auto, Monitor 1, or Monitor 2.
- **Audio delay** (main zone, default: empty): in ms, for lip sync.
- **Speech clarity** (main zone, default: leave it as it is)
- **Switch on the linked player** (default: off): the streaming box on the input.
- **Also switch on** (default: empty): one more device, such as the TV.

<details>
<summary>Details: order, limits, lip sync</summary>

- An activity switches the zone on, selects the input, then sets the sound mode, HDMI
  output, audio delay, volume, and speech clarity. The devices are switched on last,
  without waiting for them.
- **Highest volume** also brings the zone down when someone turns the knob. An
  announcement does not end it. After a restart it holds again if the zone is still on
  the input.
- With Auto Lip Sync on, the receiver may correct the audio delay itself.
- Case and spaces in names do not matter. One name is used once.
- A zone's first activity adds its **Activity** select, its last one removes it. No
  restart needed.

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

- Power, volume, mute, source, and the settings the receiver gives over HTTP. Changes made
  on the receiver show within 10 seconds, whatever the check interval says.
- Everything else is unavailable. Model-dependent settings show up only if an earlier start
  or the capability check saw them.
- Signal information and setup settings are not read again by themselves.
- The receiver test and the capability check need telnet.

</details>
