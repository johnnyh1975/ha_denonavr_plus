# Removing Denon AVR Plus

How to remove it, and what stays behind.

**Did you take the receiver over from another integration?** Use **Configure > Undo the move** first. It
gives the entity IDs back to the old integration and switches that on again.

1. Open **Settings > Devices & services > Denon AVR Plus**, select **⋮** on the receiver's entry, and then
   **Delete**. This removes the devices and entities.
2. Remove the integration where you installed it: under **Settings > Marketplace > Installed**, or in HACS
   before Home Assistant 2026.11. Installed by hand? Delete `custom_components/denonavr_plus` in your
   configuration folder.
3. Restart Home Assistant.

**What stays:** the settings on the receiver, and your automations, scripts, and dashboards. Entities they
use show as unavailable until you change them.
