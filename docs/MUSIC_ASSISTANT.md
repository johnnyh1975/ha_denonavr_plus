# Music Assistant

How to play Music Assistant's music on the receiver, in the zone you choose, and see it on the receiver's card.

<p><img src="images/guide/more-info-music-assistant.png" alt="The receiver's player shows what Music Assistant plays (example data)" width="440"></p>

## Two ways

| | The provider for these receivers | Music Assistant's own HEOS, AirPlay, or DLNA |
|---|---|---|
| **You install** | [Denon & Marantz AVR](https://github.com/johnnyh1975/ma-denon-avr), in Music Assistant 2.11 or newer | nothing |
| **Zones in Music Assistant** | a player per zone, grouped like speakers | one player for the receiver |
| **You choose the zone** | in Music Assistant | with **Music plays in** in Home Assistant |
| **Steps below** | step 2, and 3 if you like | all three |

<a id="the-denon--marantz-avr-provider-for-music-assistant"></a>

### Install the provider

1. In Music Assistant, open the **Marketplace** and switch on the community catalog, as an administrator.
2. Install **Denon & Marantz AVR**.
3. Did you use Music Assistant's HEOS provider for the receiver? Use **Take over from the HEOS player** in the settings of the
   new player.

It runs beside this integration, because it reads the receiver over HTTP. Leave its telnet option off, as it is by default. The
sound goes over AirPlay, or DLNA. More in [its README](https://github.com/johnnyh1975/ma-denon-avr#install).

## Set it up

### Step 1: Let Music Assistant control the zone

Skip this with the provider.

1. In the settings of Music Assistant's **Home Assistant** provider, add the receiver's **Music**, **Music volume**, and **Music
   muted** under *Player power control entities*, *Player volume control entities*, and *Player mute control entities*.
2. In the settings of the receiver's player, under **Player controls**, choose **Music** for power, **Music volume** for volume,
   and **Music muted** for mute.
3. In Home Assistant, choose the zone with **Music plays in**.

<p><img src="images/guide/music-plays-in.png" alt="Music plays in zone 2, while the main zone stays on its input (example data)" width="300"></p>

Music Assistant then turns that zone on and to the network input, and off when the music stops. It never ends a film on another
input, and never turns the TV up.

A receiver with one zone has no **Music plays in**. Take its **Network Music** switch and media player instead.

### Step 2: Show it on the receiver's card

Under **Configure > Playback**, link the network input to Music Assistant's player of the receiver.

- The receiver's card shows what Music Assistant plays, and skip and shuffle work on its queue.
- Its library is in the receiver's media browser, and voice search finds it.
- Turning the zone off pauses Music Assistant.

If the input is not linked, a repair says so. Where it found the player, submit the repair, and this step is done.

### Step 3: Let the receiver follow (optional)

Switch on **Main zone switches to this input when the player starts** for the network input. The receiver then follows Music
Assistant without the power control, too. Switching between linked inputs pauses the player left behind, such as an Apple TV.

## Announcements

Announcements on the receiver's player go over HEOS. Without HEOS, they play through the linked Music Assistant player. If they are too
loud there, switch off Music Assistant's own announcement volume for that player.

## Who does what

| Job | Where |
|---|---|
| Power, input, volume, sound mode, zones, tuner | this integration |
| HEOS favorites, playlists, and local servers | this integration, over HEOS |
| Announcements | this integration |
| Your library, streaming services, queues, many speakers | Music Assistant |
| Groups with other HEOS speakers | Denon HEOS, which may run alongside |

<details>
<summary>Details: HEOS, AirPlay, or DLNA</summary>

- **HEOS** starts the receiver's network player by itself, but its display shows a plain stream.
- **AirPlay** is for receivers without HEOS, such as the AVR-X2000. It sends title and cover to the display and adds about two
  seconds of delay. Whether these switch to the same network input as **Network Music** has not been tried yet.
- **DLNA** is for where neither works.
- All of them know the receiver as one player. The music plays in the zone that is on the network input.

</details>

<details>
<summary>Details: volume, power, and zones</summary>

- **Do not leave the volume to Music Assistant's AirPlay or HEOS volume.** The receiver applies it to the main zone even while the
  music plays in zone 2, so it would change the TV's volume.
- Music Assistant waits up to 15 seconds for the switch to report on. It does so once the zone is on and on the network input.
- Zone 2 can also join the main zone. Whether it can play a stream of its own has not been tried yet.
- While Music Assistant is idle, a HEOS favorite or a phone's stream keeps its own title and controls.
- The network input has no **full volume** option, because Music Assistant's volume may be the receiver's.

</details>

<details>
<summary>Details: Sendspin, and hiding the second player</summary>

- **Sendspin**, for playing in sync across rooms, is not built into Denon or Marantz receivers. Music Assistant can take one in through
  its AirPlay bridge. Not yet tried with a receiver. In step 2, link the player Music Assistant shows for it.
- **Denon HEOS** shows the same music a second time. Hide one of the players, or remove Denon HEOS if you have no other HEOS speakers.

</details>
