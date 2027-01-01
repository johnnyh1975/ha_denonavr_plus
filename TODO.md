# Roadmap — features that can, could, or may be added

What is planned for the next versions, then what else the receiver exposes that
this integration does **not** yet surface, grouped by menu/area. Each item there
notes the transport (telnet port 23, goform HTTP 8080, setup config HTTPS 10443,
HEOS 1255, calibration TCP 1256), the command/tokens, and a confidence tag:

- **can** — mechanism known and verified; a small, well-understood addition.
- **could** — mechanism known but needs a live-verify pass or is context-gated.
- **may** — plausible but unproven; needs reverse-engineering or specific hardware.

The integration only ever creates an entity when the connected receiver
advertises the capability, so every item below is additive and self-gating.

## Planned

In order of priority within each version. What has to be seen on a receiver
first says so; the last items move on when a version gets too large.

### 2.4.0 — Music, signal, and settings

- **Playback and announcements over DLNA** on receivers without HEOS, such as
  the AVR-X2000 (a UPnP media renderer). First: whether an AVR-X2000 plays an
  address it is sent, reports the end and returns to its input.
- **Turn on by infrared** through Home Assistant's infrared platform, for a
  receiver that is not on the network in standby. The Denon power on code has to
  be confirmed on a receiver.
- **Surround Level Compensation** (setup interface, `/ajax/audio` `type=9`). An
  AVR-X2600H does not have it, an AVC-X3800H does (Varitras/Denon-Control). To
  confirm on a newer receiver.
- **Does the receiver report the end of a signal?** To see on an AVR-X2600H; the
  next two depend on it.
- **Turn a zone off after a while without a signal**, on inputs without a linked
  player (those with one have it already).
- **Recover the sound by itself**, once, when the linked player plays and no
  signal arrives.
- **Audio delay by picture format** (frame rate, SDR, HDR10, Dolby Vision).
- **Guest mode**: a switch per zone with a lower volume limit and fewer inputs.
- **Telnet for other programs**: pass the receiver's one session on to them.
- **Energy estimate, hours per input and format, a picture of the speaker
  layout**: last, as the use is uncertain.

### With a tester

- Bass, treble, and the graphic EQ on a speaker preset with Dirac Live: whether they
  need Dynamic EQ and MultEQ off there too. A Marantz AV 20 shows the graphic EQ as
  settable there with the Dirac filter off.
- 12 V triggers: whether a receiver takes a new value. A Marantz AV 20 answers
  them; the receiver test does not try them.
- Zone 3 levels, sleep timer and auto standby: a Marantz AV 20 answers them
  (issue #16). Zone 3 tone: no receiver has been asked yet.
- Auro-3D mode: a Marantz AV 20 kept `EXP` when `DRCT` was sent; other values and
  signals are untried.
- Signal information of receivers from 2014 to 2016
  (`AppCommand0300`); a guided speaker layout for the AVC-X3800H and AVC-X3900H.

## Audio
- **could — Surround-parameter extras** (telnet `PS…`: `PSPAN` Panorama, `PSDIM`
  Dimension, `PSCEN`/`PSCEI` Center Image/Width, `PSSTW`/`PSSTH` Stage Width/Height,
  `PSBSC` Bass Sync, high/low-pass filters). All are DSP
  **mode-gated** — the receiver only accepts/reports them in the matching sound
  mode, so each must be live-verified while that mode is active.
- **may — Dirac per source and speaker-arrangement state** (telnet
  `PCDIRAC<source>SP<preset> <slot>|OFF`, `SSPRSPR<preset> NON|USE`; recorded on an
  AVC-X3800H by Varitras/Denon-Control). Unconfirmed here. The Marantz AV 20 of
  issue #16 has Dirac Live and could settle them.

## Video / Picture
- **could — Output Settings** (`/ajax` video `type=4`): video conversion, i/p
  scaler, resolution, sharpness, progressive mode. `/ajax`-only, and each is gated
  on Video Conversion being on + an active signal — build behind those gates.
  An AVR-X2600H has the i/p scaler without video conversion
  (`tests/fixtures/AVR-X2600H/pages/ajax_video_4.xml`); resolution, progressive mode and
  aspect ratio are grayed out there while it is off, probably because of it. The
  choices of `IpScaler` depend on its `group` (Sourced, morphx666/Theater: 1: 1 analog
  and HDMI, 2 analog, 3 off; 2: 1 HDMI, 3 off; 3: 2 analog, 3 off; 4: 1 on, 3 off). The
  resolution is `Resolution` on the X2600H and `ResolutionHDMI` on the X3600H.
- **may — HDMI scaler, screen saver** (`/ajax` video `type=13` and `type=12`). Absent on the reference unit (X3600H);
  add when a device advertises them (availability map `type=1`).

## Speakers / Calibration
- **could — Speaker "for" assignment** (`/ajax` speakers `type=2`, `SpeakerFor`).
  Read-only on the reference unit (no `<List>`); becomes a settable select on
  configs where the receiver offers a list — reuse the amp-assign controller.
- **may — Full Audyssey MultEQ calibration** (TCP **port 1256**, JSON frames;
  transport `avr/transport/tcp_client.py` is already built and reserved). Reading
  amp/speaker/distance is non-disruptive (`GET_AVRINF`/`GET_AVRSTS`); the measure/
  write path (`ENTER_AUDY`, `SET_COEFDT`, filter coefficients) is a large, stateful
  sub-protocol that interrupts playback — a separate opt-in module, never wired
  into the live coordinator.
- **may — Bass sync, LFE distribution, 2-channel playback, XLR/pre-out assign**
  (`/ajax` speakers `type=9/12/16/18`). `/ajax`-only advanced setup; lower daily
  value, mostly set-once.

## Inputs / General / System
- **could — Input assignment / rename / hide** (rename & visibility are already
  *read* via `SSFUN`/`SSSOD`, the sockets via `/ajax` inputs `type=2`; making them settable, plus per-input decode-mode and
  level-trim, is `/ajax` inputs-menu territory).
- **may — Display/General options** (language, timezone, per-zone power-on
  defaults, setup lock). `/ajax` general/globals menus; mostly set-once, some
  setup-lock gated (HTTP 423).
- **could — Network control and locks** (`/ajax` network `type=5`, `Control` 1 = always on, 2 = off in standby;
  globals `type=11`, `MenuLock` and `CIMode`, 1 = on, 2 = off; globals `type=9`, `BtHeadphonesSingleUsed`, 1 = only
  Bluetooth headphones play). Read on an AVR-X2600H with 1, 2, 2 and 0. They would say for certain why the receiver cannot be reached in standby, or why it
  refuses a setting.
- **could — What the quick selects hold** (`/ajax` general `type=21`). An AVR-X2600H does not have that
  menu (`QuickSelectOptions` 1 in general `type=1`); the receiver test
  reads it, so a report from a newer model shows the layout.
- **could — Channels apart from video** (`/ajax` info `type=2`). An AVR-X2600H answers `type=3` and gives HTTP 500 for
  `type=2`, with a signal too. *Input channels* and *Active speakers* (both start off) are made there all the same and
  stay empty, and the page is asked for every time. One failed read must not take them away from a receiver that has it.
- **may — The MAC from the network page** (`/ajax/network` `type=2`, `MacAddress/Ethernet` and `/WiFi`; recorded on
  an AVR-X2600H). Deviceinfo of a Marantz AV8805A gives only zeros for a while (issue #63); this page could tell the
  MAC at the first setup. Whether it has the right one at that moment is not known.

## Cross-cutting
- **could — Newer receiver models.** Amp-assign options are device-driven off the
  queried `AmpType`; the option table covers the current lineup (2ch … 15-channel,
  Atmos height types). A 2024+ model adding a new `AmpType`/`AssignMode` id would
  extend the table once that device's setup data is available.
- **may — goform AppCommand.** The `/goform/AppCommand.xml` batch API answers
  only when a line break follows the XML declaration (an AVR-X1700H returns an
  empty `<rx></rx>` without it). While telnet is down it replaces the StatusLite
  page of every zone but the main one; it could replace more polling. Not
  needed today (telnet push + StatusLite cover it).
