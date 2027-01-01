# Video and HDMI

## Hardware

| Feature | AVR-X2000 | AVR-X2600H |
|---|---|---|
| HDMI inputs / outputs | 7 / 1 (Sourced, retailer specifications) | 8 / 2 (Sourced, product sheet) |
| 4K | upscaling and pass-through (Sourced) | 4K/60 pass-through, upscaling (Sourced) |
| HDR10, HLG, Dolby Vision | Unverified, expected absent | Sourced |
| ARC / eARC | ARC: Documented (`SDARC` event); eARC: Unverified, expected absent | eARC on one output (Sourced) |
| HDCP 2.3 | Unverified, expected absent | Sourced |

"Expected absent" rests on the release year (2013) and the absence of any
mention in the model's sources; no source excludes the feature outright.

## Input selection

| Command | Purpose | Values | Notes |
|---|---|---|---|
| `SI<source>` | Input source | see [command reference](03-command-reference.md) | Renamed and hidden sources: `SSFUN`/`SSSOD` on HEOS-era receivers; on the AVR-X2000 only through `AppCommand.xml` (`functionrename`, `functiondelete`, Documented in its recorded responses) |
| `SV<source>`, `SVON`, `SVOFF` | Video select: picture from another source | | `SVSOURCE` on older documents |
| `SD…` | Audio input mode | `AUTO`, `HDMI`, `DIGITAL`, `ANALOG`; reported also `ARC`, `NO` (2015: `7.1IN`) | |
| `DC…` | Digital input mode | `AUTO`, `PCM`, `DTS` | Not supported on Cinema 70s (community) |

Source names differ by generation: the AVR-X2000 has `AUX1` and
`USB/IPOD`, no `BT` and no `PHONO`; the 2015 document adds `BT`, `PHONO`
(X4200W only among the four), `AUX2` to `AUX7`. The AVR-X2600H has a phono
input and Bluetooth (Sourced), so `SIPHONO` and `SIBT` are expected (To test).

## Video output (`VS…`)

| Command | Values | AVR-X2000 | 2015 doc |
|---|---|---|---|
| `VSASP` | `NRM` (4:3), `FUL` (16:9) | Documented | X4200W–X2200W |
| `VSSC`, `VSSCH` | Resolution analog / HDMI: `48P`, `10I`, `72P`, `10P`, `10P24`, `4K`, `AUTO` (2015: `4KF` = 4K 60/50) | Documented | X4200W–X2200W; `4KF` X4200W, X3200W |
| `VSAUDIO` | HDMI audio to `AMP` or `TV` | Documented | all four |
| `VSVPM` | Video processing `AUTO`, `GAME`, `MOVI` | Documented | X4200W–X2200W |
| `VSMONI` | HDMI output `1`, `2`, `AUTO` | — (one output) | X4200W and X2200W in the table; the X3200W column is empty although it has two outputs, likely a document error |
| `VSVST` | Vertical stretch | — | none of the four |

AVR-X2600H: two outputs, so `VSMONI` is expected (To test; Tested on
AVR-X3600H by this integration).

## Picture (`PV…`)

| Command | AVR-X2000 | 2015 doc |
|---|---|---|
| `PV` mode | `OFF`, `STD`, `MOV`, `VVD`, `STM`, `CTM` | adds `DAY`, `NGT` (ISF) |
| `PVCN`, `PVST` | 44–56, 50 = 0 | `000`–`100`, `050` = 0 |
| `PVBR` | 00–12 | `000`–`100`, `050` = 0 |
| `PVHUE` | 44–56 | none of the four |
| `PVDNR` | `OFF`, `LOW`, `MID`, `HI` | same |
| `PVENH` | 00–12 | 00–12 |

The X1200W column is empty for every `PV` command: entry-level models have
no picture adjustment. This integration encodes the centered controls with
three digits; on the AVR-X2000 that is the wrong width (To test).

Picture writes only take effect with an active HDMI video signal
(maintainer's notes, AVR-X3600H).

## Signal status

The receiver reports the current video signal in undocumented places:
telnet `SYSDVIN ?` / `SYSDVOUT ?`, and the setup interface's
`/ajax/info/get_config?type=3` (resolution, HDR format, color space, pixel
depth, FRL rate, ALLM, QFT for input and output). Both give the resolution
in the same words: `1080p:50Hz` or `4K:60Hz` on an AVR-X2600H, `4K60` on an
AVR-X2700H, `---` without a signal. Which fields come differs: an AVR-X2600H
sends resolution, HDR, color space (`BT.2020` with HDR10) and pixel depth only,
an AVC-A10H also FRL rate, ALLM and QFT, and colorimetry with HDR10
(`tests/fixtures`).

The receiver also sends these lines by itself, an AVR-X2600H every minute
and in standby too: `SYSDVIN`, `SYSDVOUT`, `SYSDV END`, `SSINFSIGHDR I…` and
`SSINFSIGHDR O…` (`IHDR10`, `I --- `), `SSINFSIGCOS` and `SSINFSIGPIX` (two
digits, `00`–`99`, meaning not yet known). An AVR-X2700H sends
`SSINFSIGGMS` and `SSINFSIGFRL I ---` too. The integration takes
resolution and HDR from them for its video sensors (package 182). See the
[command reference](03-command-reference.md#undocumented-tokens-on-current-receivers)
and the [network page](02-network-and-protocols.md#setup-config-api-https-10443-http-11080).

The 4K signal format *Standard* (`/ajax/video/get_config?type=8`, `Format` 1, as the
receiver's menu shows it) does not rule out HDR or 10 bit: an AVR-X2600H set to it
passed 4K 60 Hz HDR10 with 10 bit, by its own report (Tested).

### Limits

Some receivers can limit per input what they offer a player over HDMI (*Limit
Mode* in the HDMI diagnostics, setup interface section `advanced`, `type=8`,
recorded on an AVC-X3800H by Varitras/Denon-Control; an AVR-X2600H answers it
with HTTP 500). The integration does not read that section, because it also
starts hardware tests.

The information page (`/ajax/general/get_config?type=12`, `Zone/MainZone`)
tells the limits of the input played: `LimitHDCP`, `LimitHDR`,
`LimitDeepColor`, `LimitDolbyVision`, `LimitDTSX`, `LimitAtmos`, and
`LimitPCM2ch`, 1 limited, 2 not (Sourced, morphx666/Theater). An AVR-X2600H
gave 2 for all of them (Tested), also without the menu.

`LimitMaxRes` has values of its own (Sourced, morphx666/Theater: 1 no limit, 2 4K 3G, 3
1080p, 4 720p, 5 480p, 6 4K 18G, 7 4K 9G). Without a limit the AVC-X3800H has 6, and 3 for
TV Audio; the AVR-X2600H gave 2 with a 4K picture, and 3 on TV Audio (Tested).

The HDMI diagnosis over telnet (`SYHDMIDIAG…`) has the same fields, and the
AVR-X2600H gave `MAXRES 1080P` and `HDR NO` on TV Audio. So it most likely tells
these limits, with `NO` for not limited, and not what the TV takes (To test).

## HDMI setup

HDMI-CEC, ARC/eARC, pass-through in standby, power-off control, TV audio
switching, OSD position and the 4K signal format have no telnet command. On
HEOS-era receivers this integration reads and writes them through the setup
config API (video section, Tested on AVR-X3600H). On the AVR-X2000 they are
menu-only.

The output settings (`/ajax/video/get_config?type=4`) have the i/p scaler,
`IpScaler`. Its choices depend on its `group` (Sourced, morphx666/Theater):

| `group` | Values |
|---|---|
| 1 | 1 analog and HDMI, 2 analog, 3 off |
| 2 | 1 HDMI, 3 off |
| 3 | 2 analog, 3 off |
| 4 | 1 on, 3 off |

An AVR-X2600H has group 4 and can set it, an AVR-X3600H group 2, grayed out with
video conversion off; an AVC-X3900H has none (recorded). While it is off on the AVR-X2600H,
`Resolution`, `ProgressiveMode`, and `AspectRatio` are grayed out. Writing
`<IpScaler>1</IpScaler>` is To test.

The receiver stores the i/p scaler for each input (Sourced, the AVR-X2700H manual), and
the page tells the one of the input the main zone plays. An HDMI-only setting: an input
without an assigned HDMI socket has it grayed out.

Some libraries switch CEC with IR codes sent over telnet
(`RCKSK0410826` / `RCKSK0410827`); the codes are model-specific and not
documented for either receiver. Unverified.
