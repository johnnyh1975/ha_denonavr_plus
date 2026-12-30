# Automations and dashboards

Blueprints, triggers, and cards to copy. For the actions they use, see [Actions](ACTIONS.md).

| I want to | Go to |
|---|---|
| use a ready automation | [Blueprints](#blueprints) |
| copy a dashboard | [Example dashboard](#example-dashboard) |
| turn the bass up or down during a film | [Volume and subwoofer](#volume-and-subwoofer) |
| use a card made for receivers | [Cards by others](#cards-by-others) |
| react when input, sound, or picture changes | [Triggers for changes](#device-triggers-changes) |
| get a message when something is wrong | [Problem sensor](#a-message-when-something-is-wrong) |
| turn on a receiver without network standby | [Turn on requested](#device-trigger-turn-on-requested) |
| react when the receiver follows a player | [Input followed](#event-input-followed) |
| build an equalizer with faders | [Graphic equalizer card](#graphic-equalizer-card) |
| develop a card for others | [Building cards](CARDS.md) |

## Blueprints

Import them under **Settings > Automations & scenes > Blueprints > Import** with the file's address.

| Blueprint | What it does |
|---|---|
| [TV on, receiver on](../blueprints/automation/denonavr_plus/tv_on.yaml) | The receiver turns on with the TV, on its input, and off with it. Optional: a sound mode and a volume. |
| [Night mode](../blueprints/automation/denonavr_plus/night_mode.yaml) | Between two times, the volume stays below a limit. Optional: Dynamic Volume and speech clarity. |
| [Wake up with the radio](../blueprints/automation/denonavr_plus/wake_up.yaml) | On chosen days, a zone comes on quietly and gets louder over some minutes. |
| [Music follows to another zone](../blueprints/automation/denonavr_plus/music_follows.yaml) | While the main zone plays, zone 2 or 3 joins when someone is in its room, and turns off when it is empty. Optional: only some inputs, and a volume. |
| [Quiet during a call](../blueprints/automation/denonavr_plus/call.yaml) | A zone pauses, or is muted, while the phone rings or a call runs. |

<p><img src="images/guide/wake-up-blueprint.png" alt="The blueprint wake up with the radio (example data)" width="640"></p>

- **TV on** and **Music follows** turn a zone off only while it still plays the TV, or follows the main zone.
- **Quiet during a call** goes on afterwards unless the input changed. It needs an entity that tells of the call. If your phone
  gives none, switch a helper with a shortcut.

## Tips for your own

- **Do not wait for the receiver to start.** Choosing an input or a sound mode turns the zone on first, unless **Choose the
  input in standby** is on.
- **Use quick selects for scenes.** One command sets input, sound mode, and volume as stored on the receiver.
- **Set exact levels in dB** with `number.set_value` on the zone's volume.
- **Play a doorbell as an announcement** (`announce`). Power, input, volume, and mute come back by themselves.
- **Let the receiver follow your Apple TV** with [an option](OPTIONS.md#playback) instead of an automation.
- **Use an entity before a raw command**, because raw commands are not checked.

## Example dashboard

[examples/dashboard.yaml](../examples/dashboard.yaml) uses only Home Assistant's own cards. Paste it into a dashboard's raw
configuration editor, and replace `avr_x2600h` with your receiver's entity IDs.

![The example dashboard (example data)](images/guide/dashboard.png)

- **The media control card** shows what plays, or the input's picture.
- **Activities** are buttons on top, once you [set some up](OPTIONS.md#activities).
- **One tile** has volume, source, and sound mode.
- **Quick selects** are buttons. Name them on the receiver: four short names fit.
- **Volume in dB** is the number on the receiver's display.
- **Subwoofer** is a slider for the bass, see [below](#volume-and-subwoofer).
- **Why no sound?** is a button. Its answer is a notification.
- **The tuner** shows only while it plays.
- **Zone 2** has its own section.

Activities look good as buttons, too:

<p><img src="images/guide/activity-buttons.png" alt="Activities as buttons above volume, source, and sound mode (example data)" width="500"></p>

```yaml
type: tile
entity: select.avr_x2600h_activity
name: Activity
features_position: bottom
features:
  - type: select-options
    style: buttons
```

### Volume and subwoofer

Two sliders for the film night, as one card:

<p><img src="images/guide/volume-subwoofer.png" alt="A card with a slider for the volume and one for the subwoofer level (example data)" width="440"></p>

```yaml
type: vertical-stack
cards:
  - type: tile
    entity: media_player.avr_x2600h
    name: Volume
    state_content: volume_level
    features_position: bottom
    features:
      - type: media-player-volume-slider
  - type: tile
    entity: number.avr_x2600h_audio_subwoofer_level
    name: Subwoofer
    features_position: bottom
    features:
      - type: numeric-input
        style: slider
```

- The subwoofer slider is there only if your receiver has a subwoofer level.
- It is unavailable while the subwoofer switch is off in Stereo or Direct.
- For **voices**, add `number.avr_x2600h_audio_center_level` the same way.

## Cards by others

These worked with Denon AVR Plus in a test with a simulated receiver in December 2026, not with a real one. They come from their
own authors, and we have no part in them.

| Card | What it is | Good to know |
|---|---|---|
| [denon-avr-dashboard](https://github.com/mksp1996/denon-avr-dashboard) | A page in the sidebar, like a remote | In German. Shows the settings you have enabled, too, including those on Audio, Speakers, and Zone 2 |
| [ampli-panel-card](https://github.com/madmicio/ampli-panel-card) | The front of an amplifier, with zone 2 | Set it up in YAML, because its editor does not list Denon AVR Plus. Shows *MAIN OFF* while a linked player is idle |
| [Denon Combo Card](https://github.com/tobivankenobi97/ha-denon-combo-card) | What plays, volume, source, and sound mode | Looks up missing covers on the internet; can be turned off |
| [Home Theater Card](https://github.com/mvheimburg/lovelace-home-theater) | Sources, volume, and power for a TV and a receiver | Tried without a TV. The dB need the option below |
| [Receiver-Karte](https://github.com/schwaxi/receiver-karte) | Power, volume, sources as buttons, sound mode, and what a linked player plays | In German. Shows the volume in percent |
| [Marantz Volume](https://github.com/mkraftman/mkraftman-marantz-volume) | A volume slider | The dB need the option below |

**If a card shows other dB than the receiver**, turn on [**Volume scale of the official integration**](OPTIONS.md#volume). It
changes what the percentages mean, also in your automations.

## Device triggers: changes

The receiver's device has four triggers, and each zone's device has **Input changed**.

| Trigger | Value | Example |
|---|---|---|
| **Input changed** | the input's code, and its name in `trigger.to_name` | `MPLAY`, *Apple TV* |
| **Sound mode changed** | as the receiver reports it | `DOLBY SURROUND` |
| **Audio format changed** | the decoder, none without a signal | `DOLBY ATMOS`, `PCM` |
| **Video format changed** | the input's resolution, with HDR | `3840x2160p 60Hz HDR10` |

```yaml
# Lights off when Dolby Atmos starts.
triggers:
  - trigger: device
    domain: denonavr_plus
    device_id: <the receiver's device>
    type: audio_format_changed
    to: atmos
actions:
  - action: light.turn_off
    target:
      area_id: living_room
```

`to` is optional. An input matches by code or name, the others when they contain the text, in any case.

<details>
<summary>Details: what does not count, and the event</summary>

- Not counted: what the receiver has when the integration starts, the first 10 seconds after the connection comes back,
  announcements, and the receiver test.
- `TV` is TV Audio, not Apple TV. HLG and Dolby Vision are named so in the video format.
- `trigger.from` and `trigger.to` hold the values before and after.
- The same goes to the event bus as `denonavr_plus_changed`, with `device_id`, `zone`, `kind` (`input`, `sound_mode`,
  `audio_format`, `video_format`), `from`, `to`, and `to_name` for an input.

</details>

## A message when something is wrong

The sensor **Problem** is on while the control connection is disturbed, or after settings were reset. What it covers is under
[Signal and diagnostics](ENTITIES.md#signal-and-diagnostics).

```yaml
triggers:
  - trigger: state
    entity_id: binary_sensor.avr_x2600h_problem
    to: "on"
actions:
  - action: notify.send_message
    target:
      entity_id: notify.my_phone
    data:
      title: Problem with the receiver
      message: "{{ state_attr('binary_sensor.avr_x2600h_problem', 'problems') | join(', ') }}. See Settings > System > Repairs."
```

## Device trigger: turn on requested

With network standby off, a receiver in standby cannot be reached. The trigger **Turn on requested while the receiver does not
answer** lets you turn it on another way, such as by infrared or HDMI-CEC.

```yaml
triggers:
  - trigger: device
    domain: denonavr_plus
    device_id: <the receiver's device>
    type: turn_on
actions:
  - action: remote.send_command
    target:
      entity_id: remote.living_room_ir
    data:
      command: denon_power_on
```

With such an automation, the media players stay usable and show the receiver as off. Turning one on runs the automation. Once the
receiver answers, turning on goes over the network again. After a restart of Home Assistant this works too, for a receiver it has
reached before.

## Event: input followed

When the main zone [follows a linked player](OPTIONS.md#playback), Home Assistant gets the event `denonavr_plus_input_followed`.
The logbook shows *switched to Apple TV because Apple TV started*.

| Field | Value |
|---|---|
| `entity_id` | The main zone's media player |
| `source` | The input it switched to |
| `previous_source` | The input before, or `None` when the zone was off |
| `player` | The linked player that started |

```yaml
triggers:
  - trigger: event
    event_type: denonavr_plus_input_followed
    event_data:
      player: media_player.apple_tv
actions:
  - action: light.turn_on
    target:
      entity_id: light.living_room
    data:
      brightness_pct: 20
```

## Graphic equalizer card

The [graphic EQ](ENTITIES.md#graphic-eq) is made of plain entities, so any card works. For faders, install a card such as
[wrodie/mixer-card](https://github.com/wrodie/mixer-card) as a custom repository.

<details>
<summary>The card to copy</summary>

```yaml
type: vertical-stack
cards:
  - type: entities
    entities:
      - switch.avr_x3600h_graphic_eq_enabled
      - select.avr_x3600h_graphic_eq_speaker_selection
      - select.avr_x3600h_graphic_eq_channel
      - button.avr_x3600h_graphic_eq_apply
      - button.avr_x3600h_graphic_eq_copy_curve
      - button.avr_x3600h_graphic_eq_default
  - type: custom:custom-mixer-card
    showActiveButton: false
    faders:
      - entity_id: number.avr_x3600h_graphic_eq_63_hz
        value_entity_id: number.avr_x3600h_graphic_eq_63_hz
      - entity_id: number.avr_x3600h_graphic_eq_125_hz
        value_entity_id: number.avr_x3600h_graphic_eq_125_hz
      - entity_id: number.avr_x3600h_graphic_eq_250_hz
        value_entity_id: number.avr_x3600h_graphic_eq_250_hz
      - entity_id: number.avr_x3600h_graphic_eq_500_hz
        value_entity_id: number.avr_x3600h_graphic_eq_500_hz
      - entity_id: number.avr_x3600h_graphic_eq_1_khz
        value_entity_id: number.avr_x3600h_graphic_eq_1_khz
      - entity_id: number.avr_x3600h_graphic_eq_2_khz
        value_entity_id: number.avr_x3600h_graphic_eq_2_khz
      - entity_id: number.avr_x3600h_graphic_eq_4_khz
        value_entity_id: number.avr_x3600h_graphic_eq_4_khz
      - entity_id: number.avr_x3600h_graphic_eq_8_khz
        value_entity_id: number.avr_x3600h_graphic_eq_8_khz
      - entity_id: number.avr_x3600h_graphic_eq_16_khz
        value_entity_id: number.avr_x3600h_graphic_eq_16_khz
```

Replace `avr_x3600h` with your receiver's. `value_entity_id` shows dB instead of percent. A fader between two 0.5 dB steps is
rounded to the nearest one.

</details>
