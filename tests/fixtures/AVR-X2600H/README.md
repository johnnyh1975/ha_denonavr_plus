# Setup interface answers of an AVR-X2600H

Real answers of the maintainer's AVR-X2600H, read on 2027-01-01 with an Apple TV
playing 4K 60 Hz HDR10. Nothing in them identifies the receiver; the name its
owner gave to one input is replaced by "Media Player".

- `ajax_info_3.xml`: `/ajax/info/get_config?type=3`, the live video signal.
- `ajax_general_12.xml`: `/ajax/general/get_config?type=12`, the information
  page: signal, what the TV on each HDMI output reports, main zone and Zone 2.
- `ajax_general_12_no_signal.xml`: the same page a few minutes later, without a
  signal from the Apple TV.
- `ajax_general_12_tv_audio.xml`: the same page on TV Audio (ARC). The video
  signal has an output and no input. What the TV reports is the same in all three.
- `ajax_inputs_2.xml`: `/ajax/inputs/get_config?type=2`, the input assignment.
