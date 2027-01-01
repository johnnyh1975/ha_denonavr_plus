# Actions

Every action, with its fields and an example. Each one takes a media player of the receiver as its target. For
ready automations, see [Automations and dashboards](AUTOMATIONS.md).

| I want to | Action |
|---|---|
| find out why it is silent | [`why_no_sound`](#why-no-sound-denonavr_pluswhy_no_sound) |
| find out why 4K or HDR is missing | [`picture_check`](#picture-check-denonavr_pluspicture_check) |
| start *Film* or *Music* | [`start_activity`](#start-activity-denonavr_plusstart_activity) |
| wake up to music | [`wake_up`](#wake-up-denonavr_pluswake_up) |
| change the volume slowly | [`volume_ramp`](#volume-ramp-denonavr_plusvolume_ramp) |
| turn it down for the doorbell | [`duck`, `unduck`](#duck-and-unduck-denonavr_plusduck-denonavr_plusunduck) |
| put everything back afterwards | [`snapshot`, `restore`](#snapshot-and-restore-denonavr_plussnapshot-denonavr_plusrestore) |
| see the speaker setup | [`setup_report`](#setup-report-denonavr_plussetup_report) |
| read or change the HEOS queue | [`get_queue`](#heos-queue-denonavr_plusget_queue-remove_from_queue-move_queue_item) |
| store a radio station | [`store_tuner_preset`](#store-tuner-preset-denonavr_plusstore_tuner_preset) |
| use the on-screen menu | [`remote.send_command`](#remote-remotesend_command) |
| send a raw command | [`send_command`](#send-command-denonavr_plussend_command) |

Volume levels are 0 to 1, as in `media_player.volume_set`, and stay below the zone's maximum volume.

## Why no sound? (`denonavr_plus.why_no_sound`)

Says in plain words what keeps a zone silent, in Home Assistant's language.

| Field | Required | Description |
|---|---|---|
| `fix` | no | Put right what can safely be put right. Default: false. |

```yaml
action: denonavr_plus.why_no_sound
target:
  entity_id: media_player.avr_x2600h
data:
  fix: true
response_variable: result
```

The response lists what it found: `check` (a key such as `muted`), `message`, and `fixed`.

**It fixes** a zone that is off or muted, HDMI audio that goes to the TV, and the sound of an LG webOS TV. **It only
names** the volume, speakers, and inputs, because those are your choice.

<details>
<summary>Details: what it checks, in this order</summary>

1. No telnet connection. Then nothing else can be told.
2. The zone is off, or muted, or at −60 dB or below.
3. Zone 2 follows a main zone that is off, or its input was refused before.
4. HDMI audio goes to the TV (main zone), or speakers B are selected.
5. The TV chosen in the options plays through its own speakers (LG webOS TV on TV Audio).
6. The linked player does not play.
7. The main zone's input has no signal, where the receiver reports it. If the linked player plays, it points to
   **Recover audio**. It also names the socket the receiver takes this input from, such as HDMI 6, so you can check the cable,
   or says that the input has none. It asks the receiver, for at most 3 seconds, and changes nothing.
8. On a network source: the receiver reaches no router, or not the internet. It asks the receiver, for at most 3 seconds.
   Not for USB or iPod, and not confirmed on a receiver yet.
9. On the network input: Music Assistant is set up, but not linked.

Zone 2 that follows the main zone is checked on the main zone's input. When nothing applies, it says so.

</details>

## Picture check (`denonavr_plus.picture_check`)

Compares the picture that arrives with the one that leaves, and says what makes it worse: a lower resolution, or lost HDR
or Dolby Vision. It changes nothing.

```yaml
action: denonavr_plus.picture_check
target:
  entity_id: media_player.avr_x2600h
response_variable: result
```

The response lists what it found: `check` (a key such as `hdr_lost`) and `message`.

It needs the main zone on and a receiver that reports its video, as the video sensors do.

<details>
<summary>Details: what it can tell</summary>

- It names the cause when the receiver's HDMI output resolution is set below the input.
- Otherwise it names what to check: the 4K signal format (*Enhanced*) on receiver and TV, the output resolution, and the
  cable.
- With the TV off or not connected, it says that instead.
- HDR10+ that comes out as HDR10 counts as HDR.
- Some receivers can limit an input on HDMI (*Limit Mode* in their HDMI diagnostics). When something is limited, the check
  names it (`limited`): HDR, Dolby Vision, Deep Color, HDCP, Dolby Atmos, DTS:X, or PCM 2ch only. The player then does not
  send it at all, so nothing is lost on the way. All limits are in the diagnostics file as `hdmi_limits`.
- It does not judge the TV by the receiver's own HDMI diagnosis (`SYHDMIDIAG…`), which was wrong on an AVR-X2600H. The
  diagnosis is in the diagnostics file as `hdmi_sink`. What the TV reports on the receiver's information page is there too, as
  `hdmi_monitors`; it was right on an AVR-X2600H.

</details>

## Start activity (`denonavr_plus.start_activity`)

Starts one of the zone's [activities](OPTIONS.md#activities), as its **Activity** select does.

| Field | Required | Description |
|---|---|---|
| `activity` | yes | The activity's name. Case and spaces do not matter. |

```yaml
action: denonavr_plus.start_activity
target:
  entity_id: media_player.avr_x2600h
data:
  activity: Film
```

## Wake up (`denonavr_plus.wake_up`)

Turns a zone on quietly on a source and raises the volume over some minutes. Touch the volume, and it stays there. The
blueprint [Wake up with the radio](AUTOMATIONS.md#blueprints) uses it.

| Field | Required | Description |
|---|---|---|
| `volume_level` | yes | The level to end at, 0 to 1. |
| `source` | no | An input, quick select, or favorite from the zone's list. Default: the one it plays. |
| `duration` | no | Seconds the rise takes, 0 to 3600. Default: 300. |
| `start_volume_level` | no | The level to start at, 0 to 1. Default: 30 dB below the end. |

```yaml
action: denonavr_plus.wake_up
target:
  entity_id: media_player.avr_x2600h
data:
  source: Internet Radio
  volume_level: 0.35
  duration: 600
```

## Volume ramp (`denonavr_plus.volume_ramp`)

Moves the volume to a level over some seconds. The zone has to be on.

| Field | Required | Description |
|---|---|---|
| `volume_level` | yes | The level to end at, 0 to 1. |
| `duration` | no | Seconds, 0 to 3600. Default: 10. 0 sets it at once. |

```yaml
action: denonavr_plus.volume_ramp
target:
  entity_id: media_player.avr_x2600h
data:
  volume_level: 0.45
  duration: 120
```

- The action returns at once, and the ramp runs in the background.
- Any other change of the volume, a new ramp, or turning the zone off stops it.
- It moves in the receiver's steps (0.5 dB on most models), at most four a second. In a short time the steps are larger.

## Duck and unduck (`denonavr_plus.duck`, `denonavr_plus.unduck`)

`duck` lowers a zone for a while, for the doorbell or a phone call. `unduck` brings it back.

| Action | Field | Required | Description |
|---|---|---|---|
| `duck` | `db` | no | dB to lower by, 1 to 60. Default: 20. |
| `duck` | `duration` | no | Seconds until it comes back on its own, 1 to 3600. Default: until `unduck`. |
| `unduck` | `duration` | no | Seconds the way back takes, 0 to 60. Default: 2. |

```yaml
# The doorbell rang: 25 dB lower for 30 seconds.
action: denonavr_plus.duck
target:
  entity_id: media_player.avr_x2600h
data:
  db: 25
  duration: 30
```

- Ducking twice counts from the volume before the first one, and moves the end.
- If someone sets the volume in between, `unduck` leaves it.
- A zone that is off is left alone. Turning a zone off, or a restart of Home Assistant, forgets the duck.

## Snapshot and restore (`denonavr_plus.snapshot`, `denonavr_plus.restore`)

`snapshot` remembers a zone's power, input, volume, and mute. `restore` puts them back. For your own sequences, such as a
doorbell that shows a camera for a while; announcements do this by themselves.

```yaml
action: denonavr_plus.snapshot
target:
  entity_id: media_player.avr_x2600h
```

A snapshot lives until Home Assistant restarts. `restore` without one reports an error.

## Setup report (`denonavr_plus.setup_report`)

Returns the speaker and room setup: sizes, crossovers, distances, levels, Audyssey, tone, and subwoofer. `report` holds the
data, `text` a readable version in Markdown, in English.

```yaml
action: denonavr_plus.setup_report
target:
  entity_id: media_player.avr_x2600h
response_variable: setup
```

The diagnostics file has the same report.

**A repair tells you when the setup changed** while Home Assistant was not watching, for example after a firmware update or a
reset. Changes you make yourself while it is connected raise nothing.

<details>
<summary>Details: the values, and what the repair compares</summary>

- *NON* means none set up. Receivers from about 2022 on say *YES* or *NO* instead of a size, and *full_range* for a group
  without a crossover.
- Only speakers that are set up are listed. Distances are missing while a Dirac Live filter is active.
- Levels are as calibrated. Receivers that report no such levels give the channel adjust.
- The repair compares speakers, crossovers, distances, levels, MultEQ, the Dirac filter, subwoofer mode, LPF for LFE, and
  room size. Only values known before and after count. It lists up to 20 differences.
- Tone, Dynamic EQ, and Dynamic Volume are left out, because they change with the input on some receivers.
- Ignore the repair to dismiss it. Later changes raise it again.

</details>

## HEOS queue (`denonavr_plus.get_queue`, `remove_from_queue`, `move_queue_item`)

For the main zone of a receiver with HEOS. They work as in the HEOS integration.

| Action | Field | Description |
|---|---|---|
| `get_queue` | – | Returns the first 100 items: queue id, title, artist, album, and image. |
| `remove_from_queue` | `queue_ids` | The items to remove. |
| `move_queue_item` | `queue_ids`, `destination` | The items to move, and where to, from 1. |

```yaml
action: denonavr_plus.get_queue
target:
  entity_id: media_player.avr_x2600h
response_variable: queue
```

## Store tuner preset (`denonavr_plus.store_tuner_preset`)

Stores the station that plays as a preset. A zone that is on has to play the tuner.

| Field | Required | Description |
|---|---|---|
| `preset` | yes | 1 to 56. On older receivers these are A1 to G8, so 9 is B1. |

```yaml
action: denonavr_plus.store_tuner_preset
target:
  entity_id: media_player.avr_x2600h
data:
  preset: 5
```

## Remote (`remote.send_command`)

The keys of the receiver's on-screen menu. The remote entity starts disabled.

- **Keys**: `up`, `down`, `left`, `right`, `enter`, `back`, `option`, `info`
- **Menus**: `channel_level`, `setup_menu_on`, `setup_menu_off`
- **Confirmed** so far is only the setup menu, on an AVR-X2600H. The keys follow the protocol documents.

```yaml
action: remote.send_command
target:
  entity_id: remote.avr_x3600h_remote
data:
  command: [setup_menu_on, down, enter]
```

`num_repeats` and `delay_secs` work as usual. Turning the remote on or off switches the main zone.

## Send command (`denonavr_plus.send_command`)

Sends a telnet command exactly as given, for settings without an entity. It is not checked against what the receiver can do.

| Field | Required | Description |
|---|---|---|
| `command` | yes | As in the protocol documents, for example `PSDYNEQ ON` or `MV?`. At most 134 printable ASCII characters. |

```yaml
action: denonavr_plus.send_command
target:
  entity_id: media_player.avr_x3600h
data:
  command: PSDYNEQ ON
```

- **With a response**, it returns what the receiver answers within two seconds, such as
  `{"replies": ["MV50", "MVMAX 80"]}` for `MV?`. That is every line that starts with the same two letters, so a change made at
  the same moment can be among them.
- **While telnet is down**, commands go over the web interface. A query then reports an error, because its answer comes only
  over telnet.
- It replaces `denonavr.get_command` of the official integration.
