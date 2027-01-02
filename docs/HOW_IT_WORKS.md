# How it works

Background for those who want to know: which connections there are, what your firewall has to allow, and what happens at a start.

## Connections

Home Assistant always opens the connection, and the receiver answers. Nothing needs to be opened towards the internet.

| Port | Needed | What for |
|---|---|---|
| **23** telnet | yes, unless **HTTP only** is on | Control, and changes the moment they happen |
| **8080** HTTP (80 before 2016) | yes | Finding out what the receiver has, a regular check, and control while telnet is down |
| **1255** HEOS | for music | Now playing, favorites, queue, announcements |
| **10443** HTTPS, or **11080** HTTP | for these settings | Graphic EQ, video setup, Amp Assign, and settings per input |
| **60006** HTTP | optional | Firmware version, serial number, and some sound modes |
| **1900** UDP | optional | Discovery |

Is the receiver in another VLAN? Allow ports 23 and 8080 from Home Assistant to the receiver, and the others for what you use.

**One thing leaves your network:** cover art. HEOS names a picture on the music service's server, and Home Assistant fetches it from there.
More under [SECURITY.md](../SECURITY.md).

<details>
<summary>Details: what goes over which port</summary>

- **8080**: `Deviceinfo.xml` for discovery, `…StatusLite.xml` for the check, and while telnet is down `formiPhoneAppDirect.xml`,
  `AppCommand.xml`, and `AppCommand0300.xml`. The last one also tells the channels that play, where the setup page does not.
- **10443** has a self-signed certificate. Newer firmware closes it, and 11080 takes its place. It also gives the DTS decoder's version, and
  on newer receivers the speaker layout.
- **60006** is read at setup and after a reconnect. It also chooses sound modes that have no telnet command.
- The HEOS and setup connections are opened only when the receiver has them. They do not disturb other programs.
- Port 1256 is not used.

</details>

## One control connection

Many receivers take only one telnet connection. So use one integration or program at a time. The Denon and Marantz AVR Remote app
counts while its tuner screen is open.

When telnet does not work, the integration goes on over HTTP with fewer settings, and [a repair](TROUBLESHOOTING.md#connection) tells you.

<details>
<summary>Details: what is known about several connections</summary>

- An AVC-X3700H ran two integrations side by side, reports the author of denon-connect. The author of Denon Advanced Audio reports
  collisions on an AVR-X3700H, where a second client connects every 30 seconds.
- An AVR-X1700H takes three, but sends every answer to all of them.
- You can [test your receiver](protocol/09-status-diagnostics-and-discovery.md#test-concurrent-telnet-sessions).
- The repair *"… does not accept a control connection"* comes after 5 minutes, *"Control connection to … keeps breaking"* after 5 drops in
  10 minutes.

</details>

## What happens at a start

- **The first start** asks the receiver everything and takes a few seconds.
- **Later starts** use what is known from last time and take under a second. The current values follow within a few seconds.
- **If the receiver has something new**, such as other speakers or a firmware update, the integration sets itself up once more.
- **If the receiver does not answer**, its media players are there, and the rest follows when it does. A receiver that was never reached has
  to be on for its first setup.

<details>
<summary>Details: saved state, and the diagnostics</summary>

- The state is saved at each start, and 10 seconds after a change while connected.
- A firmware update, or answers that are not known yet, make a start ask everything again.
- In the diagnostics, `start_path` says how the start went: `fast`, `preloaded`, `full`, or `offline`. `setup_timings_ms` says how long each
  part took: `entry_setup` is the whole setup, `platforms` the entities.
- Home Assistant's own setup time also counts waiting for other integrations.

</details>

<details>
<summary>Details: a receiver that answers garbled</summary>

A receiver that has run for a long time sometimes sends its description (`Deviceinfo.xml`) garbled or without its model. The last good one
then stands in. If it keeps happening, unplug the receiver for a minute.

</details>

## A new address

When the router gives the receiver a new address, Home Assistant notices and the integration follows. To change it by hand, select **⋮ >
Reconfigure** on the integration entry. It has to be the same receiver.

## The protocol

How the receivers talk, by generation, with a model comparison and test procedures: [docs/protocol](protocol/README.md). How the integration itself is built:
[ARCHITECTURE.md](../ARCHITECTURE.md).
