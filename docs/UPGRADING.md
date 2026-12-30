# Upgrading

What you have to do when you update Denon AVR Plus. Versions that need nothing from you are not listed.

**How to read it:** start at the version you have, and read up to the newest. What is new in each version is in the [release notes](../release-notes/).

## From 2.2.x to 2.3

- **Automations on *playing*:** what HEOS or the network plays now shows only on a network source or Bluetooth. On another input, such as HDMI, the
  main zone is *on* even if HEOS plays on in the background. If an automation relied on *playing* there, use the change of the input instead.
- **AVR-X2100W and AVR-X4100W:** the *Sound Mode Group* select offers Movie, Music, Game, and Pure. An automation that selects `Mus` has to use
  `Music`.
- **A control your receiver does not have**, such as a second 12 V trigger, is no longer provided. If its entity is left over, you can delete it.

**Only if every device showed up twice**, because the receiver reported its MAC address as `00:00:00:00:00:00` for a while:

- The set created later is removed at the first start, and the original entities work again.
- Point automations and dashboards back to the original entities, if you changed them to the second set. Its entity IDs often end with `_2`.
- A receiver added while it reported the zeros keeps its entities. They go on under the real address once the receiver reports it.

## From 2.1.x to 2.2

- **Check automations that set a volume level.** The top of the main zone's scale now follows the receiver's Volume Limit. A level such as
  `volume_set 0.5` can be louder than before.
- **Music Assistant with more than one zone** (optional): use the new **Music plays in** select and its **Music** switch, **Music volume**, and
  **Music muted** for the [player controls](MUSIC_ASSISTANT.md). The old setup keeps working.
- **The first start takes longer**, once. It asks the receiver every setup question again.

<details>
<summary>Details: the volume scale</summary>

- Before, the top was the `MVMAX` that the receiver reports, which wanders while the limit is off.
- With the limit off, the top is now the receiver's full scale, +18 dB on most models.
- To go lower, set the receiver's Volume Limit. The scale of the official integration (**Configure > Volume**) is not affected.
- Zone 2 follows its own Volume Limit, where the receiver has one.

</details>

## From 2.1.2 to 2.1.3

**Tuner preset select** (disabled unless you enabled it): on receivers that name their presets, such as the Marantz Cinema 60, the options are now
`01 MNM` instead of `01`.

Use the new option in automations, or play `tuner_preset/01` on the media player. That one does not change with the station.

## From 1.x

<details>
<summary>From 1.7.x to 1.8</summary>

<a id="from-17x-to-18"></a>

- **Going back:** go back to 1.7, not to 1.6. With 1.6, the channel level defaults and Zone 2's inputs would be set once more.
- **Quick select buttons** the receiver names "Quick Select 1" are now named "Quick Select 1" and "Save Quick Select 1", without the doubled word.
  Their entity IDs stay.

</details>

<details>
<summary>From 1.6.x to 1.7</summary>

<a id="from-16x-to-17"></a>

**Debug logging:** the receiver client and the media player are split into modules, each with its own logger. Log
`custom_components.denonavr_plus` to see everything.

Loggers for `…avr.device` or `…media_player` alone no longer show now playing (`…avr.media`), the tuner (`…avr.tuner`), and the media browser
(`…media_browser`).

</details>

<details>
<summary>From 1.5.x to 1.6</summary>

<a id="from-15x-to-16"></a>

- **Options as menus:** in **Playback** and **Activities**, each change is saved when you submit its last step. There is no *Save* step anymore. The
  menu shows only what is possible at the moment.
- **Zone 2 inputs** are no longer asked for in a repair. If the question was open, the list is set as proposed. Change it under
  **Configure > Sources**.
- **Help support your model** is a notification instead of a repair.
- **Quick selects** have a button each. Zone 2's start disabled.
- **Distances** of a removed speaker are hidden, as its channel level is.

</details>

<details>
<summary>From 1.4.x to 1.5</summary>

<a id="from-14x-to-15"></a>

- **Grayed setup items**, such as ARC while HDMI Control is off, show their value instead of *unavailable*. If an automation waited for
  *unavailable*, check the attribute `settable` instead.
- **Newer receivers** (AVC-X3800H, AVC-X3900H) get an **Inputs** device, a **Speaker layout** select with **Apply**, and sensors for the speaker
  connections and subwoofers. They start disabled. Show them under **Configure > Entities**.
- **New installations show fewer entities.** Channel levels, the Remote, and the Network Music switches start disabled. Yours stay as they are.
- **Zone 2 inputs:** an input leaves the list only if the zone was on and did not switch within ten seconds. Put back earlier ones under
  **Configure > Sources**.
- The device page shows the DTS decoder's version, and the network module as hardware.

</details>

<details>
<summary>From 1.3.x to 1.4</summary>

<a id="from-13x-to-14"></a>

- **Speech clarity** is a new switch. It changes nothing until you switch it on.
- **Activities** are new. A zone has the select only once you have added one.
- **Voice:** add the [sentences for Assist](VOICE.md) yourself. An LLM agent finds the new tools by itself.

</details>

<details>
<summary>From 1.2.x to 1.3</summary>

<a id="from-12x-to-13"></a>

- **New per zone:** an *Activity* sensor and a *Why no sound?* button. Both start enabled.
- **Faster start**, from the second one on. See [What happens at a start](HOW_IT_WORKS.md#what-happens-at-a-start).
- **Linked players** have a new switch, **Switch the player on and off with the input**. It is off for existing links.

</details>

<details>
<summary>From 1.2.x</summary>

<a id="from-12x"></a>

- **Inputs the receiver does not name** read as words, such as *Network*, *Tuner*, or *Internet Radio*, instead of NET, TUNER, or IRADIO. Selecting by
  the old name works. A condition or template that compares `source` needs the new one.
- **Channel levels of removed speakers** are disabled, once also those you enabled yourself. Enable them again if you want them.

</details>

<details>
<summary>From 1.1.x</summary>

<a id="from-11x"></a>

- **Sound modes in capitals** show as words on receivers before 2016: *Pure Direct* instead of *PURE DIRECT*. Selecting by the receiver's name works.
  A condition or template that compares `sound_mode` needs the new name.
- **To keep the capitals**, switch **Readable names** off under **Configure > Sound modes**.
- **New setups** start with the firmware binary sensor and the tuner preset and frequency disabled. Yours stay.
- **Zone 2 and the network input:** if *NETWORK* is missing in zone 2's list, put it back under **Configure > Sources**.

</details>

<details>
<summary>From 1.0.x</summary>

<a id="from-10x"></a>

**Sound modes show readable names**, such as *Dolby Surround* instead of *Dolby Audio - DD + DSur*.

- Selecting by the receiver's name still works, on the media player and on the select.
- A condition or template that compares the name needs the short one.
- Save scenes with the sound mode select again. Home Assistant skips the old name.
- Two modes that would get the same short name keep the receiver's names.
- The select also shows the names you set under **Configure > Sound modes**.

To keep the receiver's names, switch **Readable names** off there.

</details>

## From 0.x

<details>
<summary>From 0.9.4</summary>

<a id="from-094"></a>

- **Tuner preset and frequency** are *unknown* instead of *unavailable* while no zone plays the tuner. Change conditions and cards that check for it,
  and take the example dashboard's tuner section again. Choosing a preset switches the main zone to the tuner.
- **A setting the receiver does not take** now reports an error, and the automation stops there. To try it whatever the signal, add
  `continue_on_error: true` to that action.
- **Zone 2's input list** is chosen once if you never did: every input, or all but HDMI when the receiver reports none for zone 2. Change it under
  **Configure > Sources**.

</details>

<details>
<summary>From 0.9.3</summary>

<a id="from-093"></a>

**Marantz from 2015 on:** the select *Restorer* is gone, and *M-DAX* takes its place, with `off`, `low`, `medium`, and `high`. Delete the old one
under **Settings > Entities**, and change automations that used it.

</details>

<details>
<summary>From 0.5.x</summary>

<a id="from-05x"></a>

**Blueprint "TV on, receiver on":** import it again from the same address, and overwrite. The new version leaves the receiver alone when the TV drops
off the network.

</details>

<details>
<summary>From 0.3.1</summary>

<a id="from-031"></a>

**Zones 2 and 3 are devices of their own.** Their entity IDs stay. Give them their rooms under **Settings > Devices**.

The trigger "turned on while unreachable" on the receiver fires for the main zone only. For zone 2, choose it on the zone's device.

</details>

<details>
<summary>From 0.2.0</summary>

<a id="from-020"></a>

**Selects with fixed options** show them in your language, and their state is a key: `Medium Small` becomes `medium_small`, and `-20 dB` becomes
`minus_20_db`.

- Use the key in automations, for example `option: dark` instead of `option: Dark`.
- **Developer tools > States** shows the keys under `options`.
- Selects with options from the receiver (sound modes, sources, quick select, crossover) are unchanged.

</details>

<details>
<summary>From 0.1.0</summary>

<a id="from-010"></a>

**The volume sensor** `sensor.<receiver>_volume` is replaced by a volume you can set, `number.<receiver>_volume`, and
`number.<receiver>_zone_2_volume` for zone 2. The value is the same. Point automations and dashboards to it.

</details>

## Coming from another Denon integration

See [Switching from the official integration](MIGRATING.md), and [Move over](USER_GUIDE.md#8-move-over-from-another-denon-integration) for each step.
