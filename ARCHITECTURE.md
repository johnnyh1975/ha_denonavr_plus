# Architecture

How Denon AVR Plus is built, and the boundaries a change has to keep. For people and coding agents who work on the code.

| Question | Page |
|---|---|
| How do I contribute, and test a receiver? | [CONTRIBUTING.md](CONTRIBUTING.md) |
| Which rules does a change follow? | [AGENTS.md](AGENTS.md) |
| How is it built, and why? | this page |
| Which ports, and what happens at a start, for users? | [How it works](docs/HOW_IT_WORKS.md) |
| What does the receiver say, and in which words? | [Protocol](docs/protocol/README.md) |

## The picture

Three layers. Each one knows only what is below it.

```mermaid
flowchart TB
    subgraph HA["Home Assistant layer: custom_components/denonavr_plus/"]
        direction LR
        ENT["Entities<br/>media_player, select, switch,<br/>number, sensor, ..."]
        FEAT["Features<br/>activities, music_zone,<br/>quiet, announcement, ..."]
        COORD["Coordinator<br/>coordinator.py"]
        ENT --- COORD
        FEAT --- COORD
    end

    subgraph CLIENT["Receiver client: avr/, without Home Assistant"]
        direction LR
        DEV["DenonAvrDevice<br/>device.py and its parts"]
        PARSE["Reading and writing values<br/>parser, codec, appcommand"]
        PROFILE[("Protocol profile<br/>protocol_profile.json")]
        MODELS["State and discovery<br/>models.py"]
        DEV --- PARSE
        PARSE --- PROFILE
        PARSE --- MODELS
    end

    subgraph WIRE["Transports: avr/transport/"]
        TEL["telnet<br/>port 23"]
        GOF["goform<br/>port 8080 or 80"]
        HEOS["heos<br/>port 1255"]
        WEB["webconfig<br/>port 10443 or 11080"]
        UPNP["upnp<br/>port 60006"]
    end

    RECV(["Denon or Marantz receiver"])

    HA --> CLIENT
    CLIENT --> WIRE
    TEL <--> RECV
    GOF <--> RECV
    HEOS <--> RECV
    WEB <--> RECV
    UPNP <--> RECV
```

| Layer | Knows | Does not know |
|---|---|---|
| **Home Assistant layer** | entities, options, repairs, actions | how a command is written: it names a setting by its id, such as `front_speaker` |
| **Receiver client**, `avr/` | what the receiver can do, its state, the protocol | Home Assistant: nothing in `avr/` imports it |
| **Transports**, `avr/transport/` | one connection each: its port, framing, and pace | the settings and their meaning, and the other transports |

This is the target. Today's exceptions, not to be added to:

- **HEOS** is used directly by the media browser and its helper, the media player, the favorite button, and a sensor. The setup flow asks telnet
  directly whether it answers.
- **Wire values** are built or compared in a few entities: the power on level (`number.py`, `select.py`), and the setup page's switches (`switch.py`).
- **`goform.py`** reads power, mute, source, and volume of the status page itself, the volume with `avr/codec.py`.

New code goes through `DenonAvrDevice`.

## The way of a value

From the receiver to an entity, and from a user's choice back to the receiver.

```mermaid
sequenceDiagram
    participant R as Receiver
    participant T as Transport
    participant D as DenonAvrDevice
    participant S as AvrState
    participant C as Coordinator
    participant E as Entity

    Note over R,E: The receiver reports a change
    R->>T: telnet line, such as MV45
    T->>D: the line as text
    D->>S: the parser decodes it with the profile
    D->>C: something changed
    C->>E: write your state
    E->>S: reads the decoded value

    Note over R,E: The user changes a setting
    E->>D: async_set_control("bass", 2)
    D->>D: encodes it with the profile
    D->>T: telnet command (HTTP while telnet is down)
    T->>R: command
    R-->>T: reports the new value
    Note over R,E: From here as above
```

- **Telnet pushes.** HTTP is polled as a safety net. While telnet is down, it also stands in for reading and writing (`avr/http_fallback.py`).
- **The receiver has the last word.** An entity shows what the receiver reported, not what was sent. Two settings are collected first and sent with a
  button, and show the collected value until then: the Graphic EQ and the speaker layout.
- **Lines and pages are decoded once**, on the way in. Past that point there are numbers, booleans, and for a choice the value as the profile lists
  it, such as `AUDYSSEY` for MultEQ. The entities add the readable name. Values of the setup pages stay as the page gives them up to the entity.

### Where a value lives

| What | Where |
|---|---|
| Who the receiver is, and what it has | `Discovery` in `avr/models.py` |
| What it is doing now | `AvrState` in `avr/models.py`: zones, now playing, channel levels |
| Every other setting | `AvrState.values`, by the control's id in the profile |
| Graphic EQ, video setup, speakers | their own controllers, read over the setup interface |
| What the user chose | the options of the config entry |
| What the integration remembers for itself | stores next to the entry: `markers.py`, the last discovery, test results, backups of the receiver's settings (`backup.py`) |

`values` has text keys on purpose: the profile decides which controls exist, so a field per control would be a second list to keep in step. The ids come
from the profile and nowhere else.

**None means that the receiver has not reported it.** It is not zero, and not off ([AGENTS.md](AGENTS.md), rule 12, with today's exception).

## Decisions, and why

| Decision | Why |
|---|---|
| **What a receiver has is asked, not listed by model.** An entity is built only when the receiver advertises the setting or answers for it, and the profile knows how to speak to it | Models differ by year, region, and firmware. A list would be wrong for the next one |
| **The grammar is data**, `avr/protocol_profile.json`, checked against `avr/profile_schema.py` | A command token stands in one place, with its source |
| **The client is free of Home Assistant** | It can be tested without it, and a change in Home Assistant cannot reach the protocol |
| **One plan of the entities**, `entity_plan.py` | The start, the check after it, and the clean-up of old entities all ask the same list |
| **A start uses the last discovery** | Entities are there at once, and the receiver is asked in the background. If it reports something else, the entry is set up once more |
| **One telnet connection, paced** | Many receivers take only one, and drop commands that come too fast |
| **A setting says whether it can be changed now**, `avr/refusals.py` | Receivers silently keep some settings outside their context. The user gets the reason instead |

## Where does my change go?

| I want to add | Start at |
|---|---|
| a setting with a telnet command | the profile. Selects, switches, and numbers are built from it, then add the texts |
| a setting only the setup page has | the profile's `video_web` or `speakers_web` block, read by `avr/setup_page.py` |
| a value that comes over HTTP | `avr/appcommand.py`, with the same decoding as for telnet |
| a new wire format | a decoder in `avr/codec.py` |
| a new way to reach the receiver | a module in `avr/transport/` |
| something the integration does by itself | a module of its own next to `quiet.py` and `idle_off.py`, started in `__init__.py` |
| a changed option, unique id, or device identifier | also a step in `migrations.py` |

## Size

`avr/device.py`, `avr/parser.py`, and `media_player.py` are the large modules. They are already split by topic: the device into
`discovery.py`, `refresh.py`, `media.py`, `tuner.py`, and `http_fallback.py`, the media player into the `media_player_*.py` modules. A new topic gets
a module of its own instead of making one of these longer.
