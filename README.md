# ROEHN DINPLUG

Home Assistant custom integration for ROEHN DINPLUG processors over UDP.

## Installation

### HACS

1. In HACS, open the menu for custom repositories.
2. Add this repository as an `Integration`.
3. Download `ROEHN DINPLUG`.
4. Restart Home Assistant.
5. Go to `Settings -> Devices & Services -> Add Integration`.
6. Search for `ROEHN DINPLUG` and complete the config flow.

### Manual

Copy `custom_components/roehn_wizard` into your Home Assistant `custom_components` directory, restart Home Assistant, and add the integration from the UI.

## Configuration

The config flow asks for:

- `Host`
- `Port`
- `Scan interval`

## Validation

This repository includes GitHub Actions for HACS validation and Home Assistant Hassfest validation.

## Savant profile

The matching RacePoint Blueprint profile is available at
[`savant_profiles/absolute controls_dinplug.xml`](savant_profiles/absolute%20controls_dinplug.xml).

Version 3.02 corrects two-address `GETLOAD` commands, `R:LOAD` response parsing,
the duplicate lux status-message name, and keep-alive acknowledgement handling.
