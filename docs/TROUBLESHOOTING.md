# Troubleshooting

Find what you see, and what helps.

**No sound?** Press the zone's **Why no sound?** button. **No 4K or HDR?** Press **Picture check** on the receiver. Both name the cause.

<p><img src="images/guide/why-no-sound.png" alt="Why no sound? found the main zone muted and turned the sound on again (example data)" width="440"></p>

| What is wrong | Go to |
|---|---|
| Setting it up, turning it on | [Connection](#connection) |
| No sound, no picture, missing sound modes | [Sound and picture](#sound-and-picture) |
| Missing entities, settings that jump back | [Entities and settings](#entities-and-settings) |
| Apple TV, Music Assistant, HEOS | [Linked players and music](#linked-players-and-music) |
| Nothing here fits | [Get help](#get-help) |

Text in quotes is the title of a repair under **Settings > System > Repairs**.

## Connection

### The receiver cannot be added

**Description:** Setup says *cannot connect*. The receiver is in standby without network standby, or port 8080 is blocked.

**Resolution:** Turn the receiver on, check [network standby](USER_GUIDE.md#1-before-you-start), and allow port 8080 from Home Assistant.

### The receiver cannot be turned on from Home Assistant

**Description:** Network standby is off, so the receiver in standby is not on the network, and its media player is unavailable. The
*Network Control* sensor (starts disabled) says *off in standby* then, once the receiver has told its setting.

**Resolution:** Set **Network Control** (older models: **IP Control**) to *Always On* in the receiver's menu. If that is not possible,
turn it on [by infrared or HDMI-CEC](AUTOMATIONS.md#device-trigger-turn-on-requested).

### "… does not accept a control connection"

**Description:** Only power, volume, mute, input, and some settings work, with a delay. Another program holds the one control connection
(telnet), or port 23 is blocked.

**Resolution:**

1. Switch off the other integration, or [take the receiver over](USER_GUIDE.md#8-move-over-from-another-denon-integration).
2. Close the tuner screen in the Denon or Marantz AVR Remote app. It holds the connection, too.
3. Allow port 23 from Home Assistant.
4. Does the other program have to keep the connection? Switch on **HTTP only** under **Configure > Connection**.

### "Control connection to … keeps breaking"

**Description:** Changes made on the receiver show up late. The connection went down at least five times in 10 minutes, because another
program takes it over from time to time, or the network is unstable.

**Resolution:**

1. Use one integration for the receiver, or switch off telnet in the other one.
2. Close the app's tuner screen.
3. Use a cable or better Wi-Fi.

The repair goes away after 10 minutes without a drop. The diagnostics file lists the drops (`telnet_link_drops`).

### Everything is unavailable for a moment

**Description:** The receiver stopped answering. Denon AVR Plus notices after 10 seconds, and opens a new connection.

**Resolution:** Nothing. If it happens often, check the network to the receiver.

### "… reports control by apps switched off"

**Description:** Control by apps is off on the receiver (`NSARA OFF`). Nobody has seen this on a receiver yet.

**Resolution:** If settings from Home Assistant have no effect, switch control by apps on in the receiver's menu, and send us
[the diagnostics](#get-help).

### "…: receiver type not described yet"

**Description:** The device is not an AV receiver we know, for example a mini system or a new generation.

**Resolution:** Run the [receiver test](USER_GUIDE.md#7-test-a-receiver-model) from the repair, and share the result.

## Sound and picture

### No sound

**Description:** There are many causes: the zone is off or muted, HDMI audio goes to the TV, speakers B are selected, or the device sends no signal.

**Resolution:** Press **Why no sound?**. It fixes power, mute, HDMI audio, and the sound output of an LG webOS TV, and
[names the rest](ACTIONS.md#why-no-sound-denonavr_pluswhy_no_sound).

### No 4K, HDR, or Dolby Vision on the TV

**Description:** The cause is the receiver's HDMI resolution, the 4K signal format on receiver or TV, the TV's input, or the cable.

**Resolution:** Press **Picture check** while the picture plays. It compares what arrives with what leaves.

### A sound mode is missing

**Description:** The receiver offers only the modes that fit the signal.

**Resolution:** Play the signal it is for. The list follows. Did you hide it? Look under **Configure > Sound modes**.

### Music from Music Assistant sounds flat or pumps

**Description:** Both Music Assistant (volume normalization) and the receiver (Dynamic Volume) even out the loudness.

**Resolution:** Use only one of them.

### Zone 2 does not play an input

**Description:** Smaller receivers play no HDMI input in zone 2. An input that zone 2 refuses leaves its list.

**Resolution:** Use an analog input, the tuner, or network music there. Change the list under **Configure > Sources**.

### An announcement does not play

**Description:** Announcements need HEOS, or a linked Music Assistant player. Receivers from before 2016 have no HEOS.

**Resolution:** Link Music Assistant's player to the network input under **Configure > Playback**.

## Entities and settings

### An entity is missing

**Description:** Most settings start disabled, and a setting your receiver does not have is not there.

**Resolution:** Select *+N disabled entities* on the device page, or show a whole group under **Configure > Entities**.

### An input chosen with the remote does not show in the activity

**Description:** The media player shows the new input, but its state stays *on*, so Home Assistant logs nothing. The **Source** sensor logs it.
On receivers added before 2.3.0 it is disabled.

**Resolution:** Enable the **Source** sensor on the device page. For an automation, use it, or the device trigger
[Input changed](AUTOMATIONS.md#device-triggers-changes).

### A setting jumps back, or an error says that the receiver kept it

**Description:** The receiver takes some settings only with a certain signal or sound mode, and none in standby.

**Resolution:** Meet [the condition](LIMITATIONS.md#settings-that-need-a-condition), and try again.

### "The …'s setup changed"

**Description:** Speaker or Audyssey settings changed while Home Assistant was not watching, for example after a firmware update.

**Resolution:** Compare the list with what you want. If it is fine, ignore the repair. If you did not change anything, check the speaker setup on the receiver, or run Audyssey again.

### "Speaker layout changed other settings"

**Description:** A new speaker layout made the receiver reset other speaker settings.

**Resolution:** Submit the repair to go back to the layout and settings from before. What you changed yourself since then stays.

### Every device shows up twice

**Description:** The receiver reported a MAC address of zeros for a while.

**Resolution:** Update, and see [Upgrading](UPGRADING.md#from-22x-to-23).

### New texts are missing, or show raw keys

**Description:** The browser or app keeps the old texts after an update.

**Resolution:** Reload the page, or restart the companion app.

### The integration sets itself up again after a start

**Description:** The receiver reported something new, such as a firmware update or another speaker. This happens once at most.

**Resolution:** Nothing. [How a start works](HOW_IT_WORKS.md#what-happens-at-a-start) explains it.

## Linked players and music

### The receiver does not show what the Apple TV plays

**Description:** The zone plays another input, or the Apple TV is idle, unavailable, or reports no title.

**Resolution:** Check the zone's input. Then look at the Apple TV's own media player: it must show the title.

### The receiver switches inputs by itself

**Description:** **Main zone switches to this input when the player starts** is on for a device that plays in the background.

**Resolution:** Switch it off for that input under **Configure > Playback**.

### "Linked media player not found"

**Description:** The linked player was removed.

**Resolution:** Submit the repair to unlink it, or choose another player under **Configure > Playback**.

### "Music Assistant is not linked to …" or "Link Music Assistant to …"

**Description:** Music Assistant is set up, but the network input has no linked player.

**Resolution:** Submit the repair where it found the player. Otherwise, [link it yourself](MUSIC_ASSISTANT.md#step-2-show-it-on-the-receivers-card).

### "… could not play it"

**Description:** HEOS reported an error. The receiver cannot reach the address, does not know the format, or the service needs a sign-in.

**Resolution:** Check the service in the HEOS app. The repair goes away as soon as something plays.

## Get help

1. Download the diagnostics right after the problem: **Settings > Devices & services > Denon AVR Plus > ⋮ > Download diagnostics**. They
   hold about the last quarter of an hour. Addresses, MAC, and serial number are left out, but read the file before you send it.
2. [Open an issue](https://github.com/johnnyh1975/ha_denonavr_plus/issues) with your model, its firmware, and the file.

Questions fit in the [forum](https://community.home-assistant.io/t/1036327), too.
