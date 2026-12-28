# Installing without the buttons

The buttons in the [README](../README.md#installation) open the right page in your Home Assistant. This page is the way by hand.

You need Home Assistant **2026.8** or newer.

| Your Home Assistant | Use |
|---|---|
| 2026.11 or newer | [Marketplace](#marketplace) |
| 2026.8 to 2026.10 | [HACS](#hacs) |
| Without either | [By hand](#by-hand) |

## Marketplace

1. As an administrator, open **Settings > Marketplace**.
2. Search for **Denon AVR Plus**, and select **Install**.
3. If Home Assistant asks for a restart, restart it from the repair under **Settings > System > Repairs**.

**The search does not find it?** Select **Add from link**, and enter `johnnyh1975/ha_denonavr_plus`. The dialog may ask for a GitHub connection.

## HACS

1. Search for **Denon AVR Plus** in [HACS](https://hacs.xyz/), and install it.
2. Restart Home Assistant.

When you update to 2026.11, the installation moves to the Marketplace by itself.

## By hand

1. Copy `custom_components/denonavr_plus` into the `custom_components` folder of your configuration.
2. Restart Home Assistant.

## Next step

[Check network standby](USER_GUIDE.md#1-before-you-start) on the receiver, then [add it](USER_GUIDE.md#2-add-the-receiver).
