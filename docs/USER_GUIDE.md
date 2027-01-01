# User guide

From the first setup to everyday use, step by step. Each section ends with what we recommend.

**New here?** Read sections 1 to 4. The rest can wait until you need it. To look something up, go to the [reference](REFERENCE.md).

| I want to | Go to |
|---|---|
| set it up | [1. Before you start](#1-before-you-start), [2. Add the receiver](#2-add-the-receiver) |
| find a setting | [3. Find your way around](#3-find-your-way-around) |
| build a dashboard | [4. Everyday use](#4-everyday-use) |
| start *Film* or *Music* with one choice | [Activities](#activities) |
| see what the Apple TV plays on the receiver's card | [Playback](#playback) |
| limit the volume, or have each input keep its own | [Volume](#volume) |
| hide or rename inputs | [Sources and sound modes](#sources-and-sound-modes) |
| turn it on and off with the TV | [Zones and power](#zones-and-power) |
| turn it off when nobody is in the room | [Fade and turn off](#fade-and-turn-off) |
| keep it quiet at night or during a call | [Quiet mode](#quiet-mode) |
| automate it | [6. Automations](#6-automations-that-work-well) |
| check that my model works | [7. Test a receiver model](#7-test-a-receiver-model) |
| move from Denon AVR or HEOS | [8. Move over](#8-move-over-from-another-denon-integration) |
| play Music Assistant on it | [Music Assistant](MUSIC_ASSISTANT.md) |
| control it by voice | [Voice assistants](VOICE.md) |
| find out why there is no sound or picture | [Troubleshooting](TROUBLESHOOTING.md) |

*The pictures show Home Assistant with a [simulated receiver](../tools/simulate_receiver.py). Names, numbers, and settings differ on
yours.*

## 1. Before you start

Four things decide whether it runs smoothly:

- **Network standby is on.** Only then can Home Assistant turn the receiver on. In the receiver's menu, go to Setup > Network > **Network
  Control** (older models: **IP Control**), and choose *Always On*.
- **One integration at a time.** Many receivers take only one control connection. If another integration runs yours, let Denon AVR Plus
  [take it over](#8-move-over-from-another-denon-integration).
- **A fixed address** (recommended). Reserve one in your router. Home Assistant follows a new one by itself, but with a gap.
- **Ports 23 and 8080 are open**, if the receiver is in another VLAN. See [all ports](HOW_IT_WORKS.md#connections).

Then [install Denon AVR Plus](INSTALLING.md).

## 2. Add the receiver

Most receivers show up by themselves under **Settings > Devices & services > Discovered**. Select **Add** there. Otherwise:

1. Select **Add integration**, and search for **Denon AVR Plus**.

   <p><img src="images/guide/setup-1-search.png" alt="Searching for Denon AVR Plus (example data)" width="440"></p>

2. Enter the receiver's **IP address**, or leave the field empty to choose from what Home Assistant has found. Everything else is read from
   the receiver.

   <p><img src="images/guide/setup-2-address.png" alt="The IP address (example data)" width="440"></p>

3. Put the devices in their rooms.

   <p><img src="images/guide/setup-4-done.png" alt="Assigning rooms (example data)" width="440"></p>

> **Recommended:** give the **receiver** and **Zone 2** the rooms they play in. Leave the sub-devices (Audio, Video, …) empty: they follow the
> receiver.

**What setup may ask:**

- **Take over?** The receiver is already in Denon AVR, Denon HEOS, or another Denon integration. See [Move over](#8-move-over-from-another-denon-integration).
- **Check again, or continue without it for now?** The control connection is taken or blocked. You can continue: the integration connects by
  itself once it is free. See [Troubleshooting](TROUBLESHOOTING.md#connection).
- **Test the receiver?** Only for a device we do not know. The [test](#7-test-a-receiver-model) puts everything back.

<details>
<summary>Zones that find their room by themselves</summary>

Did you name the zones on the receiver (Zone Rename) after your rooms? Then the receiver and zone 2 go there by themselves, once.

<p><img src="images/guide/zone-in-its-room.png" alt="Zone 2 in the room its name on the receiver gives (example data)" width="560"></p>

</details>

## 3. Find your way around

**The integration entry** lists the receiver and its sub-devices. The gear (**Configure**) opens the options. The menu (**⋮**) has **Reconfigure**
and **Download diagnostics**.

![The integration entry (example data)](images/guide/integration-entry.png)

**The receiver's device** has what you use while listening. The settings of the receiver's menus are on the sub-devices.

![The receiver's device page (example data)](images/guide/device-page.png)

**Most settings start hidden**, because a receiver has well over a hundred. Show a single one with *+N disabled entities* on the device page, or a
group under **Configure > Entities**. See [all entities](ENTITIES.md).

**Good to know:**

- **Entity IDs are English** in every language, so examples fit every installation.
- **Some settings depend on the signal.** If a change does not stick, that is [usually why](LIMITATIONS.md#settings-that-need-a-condition).

## 4. Everyday use

**The media player** is the receiver's remote: power, volume, mute, input, and sound mode, with what plays.

<p><img src="images/guide/more-info-player.png" alt="The media player (example data)" width="440"></p>

**For a dashboard**, start from the [example](AUTOMATIONS.md#example-dashboard). It uses only Home Assistant's own cards.

![The example dashboard (example data)](images/guide/dashboard.png)

**Use these every day:**

- **Quick selects** set input, sound mode, and volume at once, as stored on the receiver. Name them there, and they have the same names here.
- **Speech clarity** makes voices easier to follow.
- **Why no sound?** names the cause when it is silent.
- **By voice**: *play TV on the living room receiver*. See [Voice assistants](VOICE.md).

## 5. Tailor it in the options

**Configure** on the integration entry opens the options. They change what Home Assistant shows and does, not the receiver. This section says
which are worth it; [Options](OPTIONS.md) has every one, with its default.

<p><img src="images/guide/options-menu.png" alt="The options menu (example data)" width="440"></p>

> **Start with these three:** a maximum volume, the inputs you use, and a link to your Apple TV or streamer.

### Volume

Per zone, in dB as the receiver shows it.

<p><img src="images/guide/options-volume.png" alt="Volume options (example data)" width="360"></p>

> **Recommended:**
> - Set a **maximum volume** for every zone. No slider, voice command, or faulty automation goes above it.
> - Set a **turn-on volume** for zones that automations switch on.
> - Set a **largest jump up** of 10 dB if voice assistants or AI agents set the volume. A slip from 30 % to 90 % then rises slowly, and you can
>   stop it.
> - Switch on **Remember the volume per input** if your sources differ in loudness.

The receiver's own remote is not limited by these. For it, use the receiver's **Volume Limit** and **Power On Level**:

<p><img src="images/guide/power-on-level.png" alt="The receiver's Power On Level, as a select and a level in dB (example data)" width="300"></p>

[All volume options](OPTIONS.md#volume)

### Zones and power

Which zones have a device, and how the receiver turns on and off.

<p><img src="images/guide/options-zones.png" alt="Zones and power (example data)" width="360"></p>

> **Recommended:**
> - Switch off a zone you do not use.
> - Choose your **Television** and the **Input for the TV**, if HDMI-CEC does not turn the receiver on and off with it.

[All zone and power options](OPTIONS.md#zones-and-power)

### Fade and turn off

<p><img src="images/guide/options-turn-off.png" alt="Fade and turn off (example data)" width="360"></p>

> **Recommended:**
> - **Fade out before off** of 8 seconds is gentle. Touch the volume during it, and the zone stays on.
> - **Off when the room is empty** for rooms with occupancy or motion sensors. A sensor that is offline counts as someone there.

[All options for turning off](OPTIONS.md#fade-and-turn-off)

### Quiet mode

A limit that holds while someone sleeps or is on the phone, even when someone turns the knob.

<p><img src="images/guide/options-quiet.png" alt="Quiet mode (example data)" width="440"></p>

> **Recommended:** choose what switches it on, such as a child's room or a night helper. Give the **Quiet mode** switch an alias such as *night
> mode* for voice.

[All quiet mode options](OPTIONS.md#quiet-mode)

### Sources and sound modes

Which inputs and sound modes you can choose, and their names. What you hid or renamed on the receiver is taken over.

> **Recommended:**
> - Hide the inputs nobody uses.
> - Rename on the **receiver** to see the names on its display, too. Rename here for Home Assistant only. Automations work with either name.

**Zone 2:** smaller receivers play no HDMI input there, only analog inputs, the tuner, and network music. Its list leaves HDMI inputs out when the
receiver reports so.

[All source](OPTIONS.md#sources) and [sound mode options](OPTIONS.md#sound-modes). To switch the mode by the signal, such as Dolby Surround for
Atmos, see [Sound by signal](OPTIONS.md#sound-by-signal). For lips and sound that drift
apart only with HDR, see [Audio delay by picture](OPTIONS.md#audio-delay-by-picture).

### Playback

Link the device on an input to its media player. The receiver's card then shows what the Apple TV plays, and its buttons control it.

<p><img src="images/guide/more-info-linked.png" alt="The receiver's player on the Apple TV's input (example data)" width="440"></p>

1. Open **Configure > Playback** and select **Link a player to an input**.

   <p><img src="images/guide/options-playback.png" alt="The Playback menu (example data)" width="440"></p>

2. Choose the input, then the player, and submit.

   <p><img src="images/guide/options-linked-player.png" alt="The linked player of an input, with its switches (example data)" width="360"></p>

> **Recommended:**
> - Link every device that Home Assistant knows.
> - **Main zone switches to this input** for devices you start with their own remote. Not for one that plays in the background.
> - **Switch the player on and off with the input** for a streamer that should wake with the receiver.
> - **Keep the player at full volume** for AirPlay and Chromecast. Not for a TV.

[All playback options](OPTIONS.md#playback)

### Activities

One choice for what you do, such as *Film* or *Music*. It turns the zone on and sets input, sound mode, volume, and more.

<p><img src="images/guide/activity-buttons.png" alt="Activities as buttons on a dashboard (example data)" width="500"></p>

1. Open **Configure > Activities** and select **New activity**.
2. Enter a name, and choose the zone.
3. Choose the input, and what else to set. What you leave empty stays as it is.

   <p><img src="images/guide/options-activity.png" alt="The second step of an activity (example data)" width="360"></p>

The zone then has an **Activity** select. You can also start one [by voice](VOICE.md) or in [an automation](ACTIONS.md#start-activity-denonavr_plusstart_activity).

> **Recommended:**
> - Name activities as you would say them.
> - Set a volume only where it should always be the same.
> - Choose the TV under **Also switch on**, so *Film* wakes it, too.
> - Set an **audio delay** only if the picture runs behind the sound.

[All activity options](OPTIONS.md#activities)

### Entities

Shows groups of settings that start hidden.

<p><img src="images/guide/options-entities.png" alt="Entity groups (example data)" width="440"></p>

> **Recommended:** **Audio** if you adjust Audyssey or tone, and **Speakers** only while you set them up. Leave **Diagnostics** off: these sensors
> change with every track and fill the history.

### Connection

The defaults suit almost every installation.

<p><img src="images/guide/options-connection.png" alt="Connection (example data)" width="440"></p>

> **Change this only if another program needs the receiver:** switch off **Now playing over HEOS** for the HEOS connection, or switch on **HTTP only**
> for the control connection. [What you lose](OPTIONS.md#connection)

## 6. Automations that work well

Five blueprints are ready to import: the TV turns the receiver on, night mode, wake up with the radio, music follows to another zone, and quiet
during a call.

<p><img src="images/guide/wake-up-blueprint.png" alt="The blueprint wake up with the radio (example data)" width="640"></p>

See [Automations and dashboards](AUTOMATIONS.md) for the blueprints, triggers such as *Dolby Atmos starts*, and tips for your own.

## 7. Test a receiver model

The test finds out which settings your model reports and takes. It is optional. Run it to confirm a model, after a firmware update, or when a setting
does not behave.

Open **Configure > Test the receiver**. It takes about six minutes, and puts everything back.

<p><img src="images/guide/test-1-start.png" alt="The start page (example data)" width="440"></p>

1. **Read capabilities** only reads, the receiver's setup pages too. Play something over HDMI for it, so that the pages show the picture. In
   these pages, the names you gave to inputs, zones, and quick selects are replaced.
2. **Test quietly** changes tone, picture, timers, and the display for a moment.

   <p><img src="images/guide/test-3-quiet.png" alt="Testing quietly (example data)" width="440"></p>

3. **Test what you hear and see** asks first. Stay in front of the TV for it, or skip it.

   <p><img src="images/guide/test-4-ask.png" alt="The question before the audible part (example data)" width="440"></p>

<p><img src="images/guide/test-5-done.png" alt="The result (example data)" width="440"></p>

**What the result means:**

- **Commands confirmed**: the receiver took the setting.
- **Precondition missing**: the setting needs something else, such as zone 2 on.
- **No effect**: the receiver ignored it, usually because of the signal. Run the test while a film plays to test more.
- **Check the receiver** as the title: set back what it lists by hand.

> **Recommended:** share the result, so that your model is listed as tested. The result page links to a report. Attach the diagnostics file, and read
> it before you send it.

A main zone that is off is turned on for the test, and off afterwards. Closing the window stops the test and puts everything back. [What it does in
detail](../CONTRIBUTING.md#what-a-command-test-does)

## 8. Move over from another Denon integration

Denon AVR Plus takes a receiver over from **Denon AVR Network Receivers**, **Denon HEOS**, and **Denon AVR** by LaserGuruGuy. Not sure yet? See
[what changes when you switch](MIGRATING.md).

Add the receiver, and it asks. If you added it earlier, a repair offers the move.

<p><img src="images/guide/move-1-offer.png" alt="The offer to take the receiver over (example data)" width="440"></p>

**What moves:**

- The entities, with their entity IDs, names, rooms, and history.
- The receiver's room and name.
- The volume scale, so that automations set the same loudness as before.

**What stays behind:** the old entry. It is disabled, not deleted. A repair lists what to change in your automations.

<details>
<summary>Details: names, rooms, and zones</summary>

- The name is the one you gave the old device, or the receiver's own from the HEOS app. A room or name the new device already has stays.
- The old integrations keep all zones on one device. Here each zone has its own, which takes the old device's room unless it has one.
- A zone you had left off is disabled here, too. Enable it on its device page.
- From Denon AVR Network Receivers, the zones' media players move. From LaserGuruGuy's Denon AVR, every entity that still exists here moves.

</details>

### From Denon HEOS

Denon HEOS is one entry for every HEOS device in the home, so what happens depends on what else is in it:

<p><img src="images/guide/move-heos-offer.png" alt="The offer to take the receiver's player over from Denon HEOS (example data)" width="440"></p>

| Denon HEOS has | What happens |
|---|---|
| only the receiver | Denon HEOS is disabled. Its player moves here and becomes the main zone's. |
| other speakers, too | Denon HEOS stays on for them. Only the receiver's player there is disabled. |

**Make a backup first.** This move has hardly been tried on real installations. [Tell us](https://github.com/johnnyh1975/ha_denonavr_plus/issues) what
does not work.

<details>
<summary>Details: both integrations, groups, and timing</summary>

- **If you also move from Denon AVR Network Receivers**, that one's player keeps the main zone, and the HEOS player stays behind.
- Where the HEOS player stays behind, a repair lists the automations that use it, and what replaces it.
- With other speakers, Denon HEOS reloads, and they drop out for a moment.
- **To keep grouping the receiver** with HEOS speakers, enable its HEOS player again. Both may run side by side, and the move is not offered again.
- The offer comes a few seconds after setup, once HEOS knows its player. The move from Denon AVR Network Receivers is offered first.

</details>

### Go back

**Configure > Undo the move** gives the entities back and switches the old entries on again. Denon AVR Plus is disabled.

<p><img src="images/guide/move-5-undo.png" alt="Undo the move (example data)" width="440"></p>

## 9. With Music Assistant

Moved to its own page: [Music Assistant](MUSIC_ASSISTANT.md).

## 10. Voice assistants and Apple Home

Moved to its own page: [Voice assistants and Apple Home](VOICE.md).

## 11. Troubleshooting

Moved to its own page: [Troubleshooting](TROUBLESHOOTING.md).

## 12. Questions

**Can I use the Denon app or another program at the same time?** The app, yes, except its tuner screen. Other integrations not reliably, because many
receivers take [one control connection](HOW_IT_WORKS.md#one-control-connection).

**How does Music Assistant fit in?** It plays the music, and Denon AVR Plus controls the receiver. [Music Assistant](MUSIC_ASSISTANT.md) says how to
connect them.

**Why can zone 2 not play my Blu-ray player?** Smaller receivers play [no HDMI input in zone 2](TROUBLESHOOTING.md#zone-2-does-not-play-an-input).

**What is the Activity sensor for?** It says in one word what a zone plays, so that an automation dims the light for a film, but not for music.
Link your players to make it reliable.
