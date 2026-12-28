# Building cards

For developers of dashboard cards and panels. Your card needs no connection to the receiver: everything is in Home Assistant's
entities. For a dashboard of your own, start from the [example dashboard](AUTOMATIONS.md#example-dashboard).

| I want to | Go to |
|---|---|
| show and control a receiver with one entity | [Start with the media player](#start-with-the-media-player) |
| see an example without code | [An example](#an-example) |
| start from a finished card | [A card to copy](#a-card-to-copy) |
| find its other settings | [Find the other entities](#find-the-other-entities) |
| show and set the volume in dB | [Volume](#volume) |
| add arrow keys for the on-screen menu | [Remote](#remote) |
| know what stays the same | [What you can rely on](#what-you-can-rely-on) |
| try my card without a receiver | [A simulated receiver](#a-simulated-receiver) |

## Start with the media player

Each zone has one media player. It has the usual attributes and actions of Home Assistant, and these attributes on top:

| Attribute | What it is | When it is there |
|---|---|---|
| `volume_db` | The volume in dB, as the receiver shows it | The zone is on |
| `max_volume_db` | The highest volume Home Assistant sets for the zone | The zone is on |
| `sound_mode_raw` | The receiver's own word for the sound mode, such as `STEREO` | The main zone is on |
| `linked_player` | The entity ID of the [player linked](OPTIONS.md#playback) to the input | The input has one |

- **Show a button only when `supported_features` has it.** Play and pause come and go with the input.
- **Take `source_list` and `sound_mode_list` as they are.** They depend on the receiver, the signal, and the user's choice.
- **Title and cover** are in the usual attributes, also for a linked player.

## An example

These are Home Assistant's own cards. The volume in dB, the limit, and the sound mode are attributes of the media player.

<p><img src="images/guide/card-example.png" alt="A tile with volume, source, and sound mode, and below it the volume in dB, the highest volume, and the receiver's word for the sound mode (example data)" width="420"></p>

```yaml
type: vertical-stack
cards:
  - type: tile
    entity: media_player.avr_x2600h
    name: Receiver
    features_position: bottom
    features:
      - type: media-player-volume-slider
      - type: media-player-source
      - type: media-player-sound-mode
  - type: entities
    entities:
      - type: attribute
        entity: media_player.avr_x2600h
        attribute: volume_db
        name: Volume
        icon: mdi:volume-high
        suffix: "\u00a0dB"
      - type: attribute
        entity: media_player.avr_x2600h
        attribute: max_volume_db
        name: Highest volume
        icon: mdi:volume-vibrate
        suffix: "\u00a0dB"
      - type: attribute
        entity: media_player.avr_x2600h
        attribute: sound_mode_raw
        name: Sound mode
        icon: mdi:surround-sound
```

Replace `avr_x2600h` with your receiver's.

## A card to copy

[examples/denonavr-example-card.js](../examples/denonavr-example-card.js) is a small card in plain JavaScript, without a library
or a build step. Change it as you like: it has the same MIT license as the integration.

<p><img src="images/guide/custom-card-example.png" alt="The example card with the title that plays, volume in dB, source, sound mode, and buttons for Dynamic EQ, Speech clarity, and Tone Control (example data)" width="420"></p>

1. Copy the file to the folder `www` of your Home Assistant configuration.
2. Add `/local/denonavr-example-card.js` as a dashboard resource of the type JavaScript module.
3. Add the card:

   ```yaml
   type: custom:denonavr-example-card
   entity: media_player.avr_x2600h
   ```

- **It finds the settings by itself.** Buttons show only for what the receiver has.
- **It hides what does not work now**, such as the volume while the zone is off.
- **It sends the volume once**, when the slider is let go.
- **It works for every zone.** Give it the media player of zone 2, for example.

## Find the other entities

The settings sit on devices of their own: Audio, Video, Picture, Speakers, Inputs, Graphic EQ, Zone 2, and Zone 3. A card that
looks only at the media player's device misses them. Each points to the receiver with `via_device_id`.

```js
// Every enabled entity of the receiver, its sub-devices and zones.
function receiverEntities(hass, playerId) {
  const player = hass.entities[playerId];
  if (!player?.device_id) return [];
  const own = hass.devices[player.device_id];
  const main = own?.via_device_id ?? player.device_id; // a zone's player points to the receiver
  return Object.values(hass.entities).filter(
    (e) =>
      e.platform === "denonavr_plus" &&
      (e.device_id === main || hass.devices[e.device_id]?.via_device_id === main),
  );
}

// One of them by its key, such as ("switch", "dynamic_eq").
const find = (entities, domain, key) =>
  entities.find((e) => e.entity_id.startsWith(`${domain}.`) && e.translation_key === key);
```

- **Search by domain and `translation_key`**, not by name or entity ID. Users rename both, and names are translated.
- **Expect gaps.** A receiver has only the settings it supports, and many start disabled. Disabled ones are not in `hass.entities`.
- **Some keys occur more than once**, such as `volume` for each zone. Compare the `device_id` as well.

| For | Domain and key |
|---|---|
| Sound mode and its group | `select`: `sound_mode`, `sound_mode_group` |
| Audyssey | `select`: `multeq`, `dynamic_volume`; `switch`: `dynamic_eq` |
| Tone | `switch`: `tone_control`; `number`: `bass`, `treble` |
| Speech | `switch`: `speech_clarity` |
| Quick select and activities | `select`: `quick_select`, `start_activity` |
| Sleep timer | `number`: `sleep_timer` |

All keys are in [`strings.json`](../custom_components/denonavr_plus/strings.json) under `entity`.

## Volume

- **Show** `volume_db`. Do not work it out from `volume_level`: by default, 100 % is the receiver's own maximum, and an
  [option](OPTIONS.md#volume) changes the scale.
- **Set** dB with `number.set_value` on the zone's `volume` number. Its `min`, `max`, and `step` fit a slider.
- **Allow for rounding.** The receiver moves in steps of 0.5 dB, zones 2 and 3 in whole dB. After 45 %, it can report 44.9 %.
- **In older versions** `volume_db` is missing. Read the `volume` number instead.

## Remote

The receiver's remote takes the menu keys with [`remote.send_command`](ACTIONS.md#remote-remotesend_command). It starts disabled,
so tell your users to enable it.

## What you can rely on

These names are checked by a test and do not disappear without an announcement in the
[release notes](https://github.com/johnnyh1975/ha_denonavr_plus/releases):

- the attributes above
- the translation keys and the sub-devices
- the commands of the remote

They are listed in [`card_api.json`](../tests/fixtures/card_api.json). New ones can come at any time.

Please do not use:

- **the integration's Python objects** (`runtime_data`). They change without notice.
- **a telnet connection of your own.** Many receivers take only [one](HOW_IT_WORKS.md#one-control-connection).

## A simulated receiver

You can build and test without a receiver. The simulator answers like a recorded one, and remembers what you change.

1. On a Mac, add the address first: `sudo ifconfig lo0 alias 127.0.0.10`
2. Start the simulator. It needs `sudo` because telnet uses port 23.

   ```bash
   git clone https://github.com/johnnyh1975/ha_denonavr_plus
   cd ha_denonavr_plus
   sudo python3 tools/simulate_receiver.py --host 127.0.0.10
   ```

3. Add the integration in a Home Assistant on the same computer, with the address `127.0.0.10`.

**Not simulated:** HEOS and the receiver's setup interface, so there is no music, graphic EQ, or HDMI setup.

## Tell us about your card

Does your card work with Denon AVR Plus, or is something missing for it? Write in the
[discussions](https://github.com/johnnyh1975/ha_denonavr_plus/discussions).
