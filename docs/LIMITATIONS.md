# Known limitations

What does not work, what works only under a condition, and what nobody has tried on a
receiver yet. Which models work is under [Compatibility](COMPATIBILITY.md); for a problem,
start with [Troubleshooting](TROUBLESHOOTING.md).

## What it does not do

- **Room correction**: the measurement stays with the receiver and Audyssey's or Dirac's own tools.
- **Groups with other HEOS speakers**: use Denon HEOS for them.
- **Music in two zones from two network sources**: the receiver has one network stream, which zones share.
- **HEOS music after an announcement** does not resume.
- **Some one-time settings** that only the receiver's web page has: the speaker layout before the Web
  Control generation, the assignment of inputs, and some zone defaults.

## Settings that need a condition

The receiver takes some settings only with a certain signal, mode, or other setting. Then the entity keeps
its old value, and an error says why where the receiver tells.

| Setting | Taken only |
|---|---|
| Sound, picture, and speaker settings of the main zone | with the main zone on, or with **Turn the receiver on for a setting** |
| Volume limit and scale, speaker preset, LPF for LFE | the same |
| Dynamic Compression, Loudness Management, LFE | while Dolby or DTS plays |
| Dialog Control | while DTS:X plays |
| Effect Level | in a DSP sound mode |
| Subwoofer off | in Direct, Pure Direct, or Stereo |
| Front speakers A/B | with Amp Assign set to Front B |
| HDMI resolution | with video conversion on and the i/p scaler on HDMI |
| Graphic EQ | with MultEQ off |
| Bass, Treble | with Tone Control on and Dynamic EQ off |
| Tone Control | with Dynamic EQ off |
| Dynamic EQ, Dynamic Volume, Reference Level Offset, LFC with Dirac Live | on a speaker preset with Audyssey (seen on a Marantz AV 20) |
| Dirac filter | on a speaker preset with Dirac Live (seen on a Marantz AV 20) |
| Contrast, Brightness, Saturation, Enhancer, Noise Reduction | in the Custom picture mode |
| Center level, restorer or M-DAX, Audyssey, graphic EQ, Dirac filter, DAC filter | while the receiver's Audio menu does not gray the item out (where it reports this) |

<details>
<summary>Details: how a change is confirmed</summary>

- The integration waits up to 1.5 seconds for the receiver to confirm a value, then asks once more.
- A menu item the receiver grays out is refused before anything is sent. The subwoofer level and
  items it hides are sent, and its answer decides: some receivers take them.
- While telnet is down, nothing comes back to confirm by. Video Mode, which needs a picture, is not
  confirmed either.

</details>

## Not tried on a receiver yet

These come from protocol documents, the `denonavr` library, or recordings. If you use one, a
[report](https://github.com/johnnyh1975/ha_denonavr_plus/discussions/categories/receiver-reports) helps.

- **Music and radio**: playing a URL over HEOS, announcements through Music Assistant, choosing
  a tuner preset or frequency, and **Music plays in** with Music Assistant
- **Back up and restore**: the graphic EQ's curves, and speaker settings other than a crossover. A Marantz
  AV 20 restored the crossover, levels, and Audyssey settings that were tried
- **Settings**: writing **Power On Level**, the 12 V triggers, the Bluetooth Transmitter, IMAX mode,
  Auro-3D Mode, and Effect Speakers
- **Receivers with Web Control**: writing the settings per input and the speaker layout
- **Options**: *Playing or idle by the input signal*, how receivers name Atmos and DTS:X for *Sound by
  signal*, and whether they report the minutes left of the sleep timer
- **Moving from Denon HEOS**: hardly tried on real installations. Make a backup first.
- **Receivers from 2010 to 2012**: none tested. On the 2011 models AVR-1912, AVR-2112CI, and AVR-2312CI,
  AirPlay in zone 2 possibly stops when **Music plays in** moves from the main zone to zone 2, because that
  turns the main zone off. An [AVS Forum FAQ](https://www.avsforum.com/threads/denon-2011-and-2012-avr-faq-setup-and-troubleshooting-guide.1550945/)
  suggests it; it is not confirmed.
