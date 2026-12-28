# Voice assistants and Apple Home

What Assist, Google Assistant, Alexa, and Apple Home can do with the receiver, and which names help. Each zone shows up as a receiver
with on and off, volume, mute, and inputs.

| Assistant | What works | Good to know |
|---|---|---|
| **Assist** | on, off, volume, mute, pause, play by name | Give the zone an alias you say easily, such as *living room receiver*. |
| **AI agents** | the same, plus activities, sound mode, *Why no sound?*, and what is playing | Expose the zone. |
| **Google Assistant** | on, off, volume, input by name | Keep input names short and distinct. |
| **Alexa** | on, off, volume, input | Knows only fixed names, see below. |
| **Apple Home** | on, off, input; volume in the Control Center's Remote | Add each zone in **accessory mode**, with a HomeKit Bridge entry of its own. |

**We recommend:**

- Hide the inputs nobody uses, and give the rest names you say out loud, under **Configure > Sources**. All assistants read that list.
- Expose only the zones and settings you really speak to.

**Names Alexa knows:** HDMI 1 to HDMI 10, TV, CD, Phono, Tuner, Game, Blu-ray, DVD, Media Player, Satellite, AUX 1 to AUX 7, and a few
more.

## Things you can say

- *Play Kino on the living room receiver* finds quick selects, inputs, and HEOS favorites.
- *Play Queen on the living room receiver* finds the library of a linked [Music Assistant](MUSIC_ASSISTANT.md).
- *Turn up the volume* moves one step. 0.5 dB is hard to hear, so set **Volume step** under **Configure > Volume** to 2 dB.
- *Set the volume to 30 percent* sets it directly.

To choose an input with Assist, expose a script that calls *Select media player source*, and say the script's name.

<details>
<summary>Details: what a search finds first</summary>

1. Names equal to what you said
2. Names that start with it
3. What linked players found
4. Names that contain it

A linked player that fails or takes more than 10 seconds is left out.

</details>

## Activities, sound mode, and *Why no sound?*

<p><img src="images/guide/assist-what-is-playing.png" alt="Assist answers what the receiver plays (example data)" width="440"></p>

An AI agent can do these as soon as the zone is exposed. The built-in Assist agent needs sentences for them:

1. Copy the file for your language from below into `config/custom_sentences/en/denonavr_plus.yaml`, or `de` for German.
2. Restart Home Assistant.
3. Expose the **Speech clarity** switch, and give it the alias *speech clarity* (*Sprachverständlichkeit*).

Then these work:

- *Start the film activity*, *start the music activity in the living room*
- *Set the sound mode to stereo*
- *Make the voices clearer*
- *Why is there no sound*, *fix the sound in the kitchen*
- *What is playing on the receiver*

<details>
<summary>English sentences to copy</summary>

```yaml
language: "en"
intents:
  DenonAvrStartActivity:
    data:
      - sentences:
          - "start [the] {activity} activity [(in|on) [the] {area}]"
  DenonAvrWhyNoSound:
    data:
      - sentences:
          - "why (is there no sound|can't I hear anything) [(in|on) [the] {area}]"
      - sentences:
          - "fix the sound [(in|on) [the] {area}]"
        slots:
          fix: true
  DenonAvrSetSoundMode:
    data:
      - sentences:
          - "(set|switch) [the] sound mode to {sound_mode} [(in|on) [the] {area}]"
  DenonAvrWhatIsPlaying:
    data:
      - sentences:
          - "what is playing on the receiver"
          - "what is the receiver playing [(in|on) [the] {area}]"
  HassTurnOn:
    data:
      - sentences:
          - "make [the] (voices|dialogue) clearer"
        slots:
          name: "speech clarity"
  HassTurnOff:
    data:
      - sentences:
          - "(voices|dialogue) back to normal"
        slots:
          name: "speech clarity"
lists:
  activity:
    wildcard: true
  sound_mode:
    wildcard: true
```

</details>

<details>
<summary>German sentences to copy</summary>

```yaml
language: "de"
intents:
  DenonAvrStartActivity:
    data:
      - sentences:
          - "starte die Aktivität {activity} [(im|in der|auf dem) {area}]"
  DenonAvrWhyNoSound:
    data:
      - sentences:
          - "warum (ist kein Ton|höre ich nichts) [(im|in der) {area}]"
      - sentences:
          - "repariere den Ton [(im|in der) {area}]"
        slots:
          fix: true
  DenonAvrSetSoundMode:
    data:
      - sentences:
          - "(stelle|schalte) [den] Klangmodus auf {sound_mode} [(im|in der) {area}]"
  DenonAvrWhatIsPlaying:
    data:
      - sentences:
          - "was (läuft|spielt) [gerade] (auf dem|der) Receiver [(im|in der) {area}]"
  HassTurnOn:
    data:
      - sentences:
          - "mach die (Stimmen|Dialoge) deutlicher"
        slots:
          name: "Sprachverständlichkeit"
  HassTurnOff:
    data:
      - sentences:
          - "(Stimmen|Dialoge) wieder normal"
        slots:
          name: "Sprachverständlichkeit"
lists:
  activity:
    wildcard: true
  sound_mode:
    wildcard: true
```

</details>

<a id="voice-intents-and-llm-tools"></a>

<details>
<summary>Details: which zone is meant, and writing your own sentences</summary>

- **Which zone:** the one you name. Otherwise, for an activity, the zone that has it; for *Why no sound?*, the main zone; for *What is
  playing*, the zones that are on. Where several fit, the zone in the voice satellite's room.
- A name the zone does not have is answered with the ones it has.
- Keep the words *activity* and *sound mode* in your sentences. They win over Home Assistant's own, so *start {activity}* alone would
  also catch *start a timer*.
- Only exposed media players of this integration count. Naming zone 2 for the sound mode means its receiver.

| Intent | Slots | What it does |
|---|---|---|
| `DenonAvrStartActivity` | `activity` | starts an activity |
| `DenonAvrWhyNoSound` | `fix` (optional) | says what [Why no sound?](ACTIONS.md#why-no-sound-denonavr_pluswhy_no_sound) finds |
| `DenonAvrSetSoundMode` | `sound_mode` | sets the main zone's sound mode |
| `DenonAvrWhatIsPlaying` | – | says input, title, and artist, and for the main zone sound mode, audio, and video format |

Each also takes `name`, `area`, or `floor`. AI agents get them as tools. The answers are in the language of the request.

</details>
