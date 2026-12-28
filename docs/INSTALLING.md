# Installing without the buttons

The buttons in the [README](../README.md#installation) open the right page in
your Home Assistant. This page is the way by hand. You need Home Assistant
2026.8 or newer.

## Marketplace (Home Assistant 2026.11 and newer)

1. As an administrator, open **Settings → Marketplace**.
2. Search for **Denon AVR Plus** and select **Install**.
3. If Home Assistant asks for a restart, restart it from the repair under
   **Settings → System → Repairs**.

The search does not find it? Select **Add from link** in the Marketplace and
enter `johnnyh1975/ha_denonavr_plus`. The dialog may ask for a GitHub
connection.

## HACS (Home Assistant 2026.8 to 2026.10)

1. Search for **Denon AVR Plus** in [HACS](https://hacs.xyz/) and install it.
2. Restart Home Assistant.

An existing HACS installation moves to the Marketplace by itself when you
update to 2026.11.

## By hand

1. Copy `custom_components/denonavr_plus` into the `custom_components` folder
   of your configuration.
2. Restart Home Assistant.

## Add the receiver

It usually shows up under **Settings → Devices & services → Discovered**. The
[user guide](USER_GUIDE.md#2-add-the-receiver) shows each step, and
[what to check first](USER_GUIDE.md#1-before-you-start): network standby, and
the ports 23 and 8080 if the receiver is in another VLAN.
