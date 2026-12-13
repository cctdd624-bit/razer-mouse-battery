# Mouse compatibility

The catalog covers 41 mouse profiles and two shared accessories. The 76 product IDs below use vendor ID `1532`. A profile selects a read protocol. It does not certify every firmware or connection.

**Local hardware check** · DeathAdder V3 Pro over USB (`00B6`). Percentage and active charging were observed. Other rows have simulated report coverage only. Windows Bluetooth readings are experimental.

When two links report the same model, the first valid reading wins in this order — USB, receiver, compatible HID, Windows Bluetooth. Two identical mice share a slot. A shared dock can appear under its own name because the power report does not include the paired model.

| Model | USB | Receiver / dock | BT HID | Preferred transaction | Charging query |
|---|---|---|---|---|---|
| Atheris | — | 0062 | — | 1F | Skipped |
| Basilisk Mobile | 00D3 | 00D4 | — | 1F | Skipped |
| Basilisk Ultimate | 0086 | 0088 | — | 1F | Yes |
| Basilisk V3 Pro | 00AA | 00AB | — | 1F | Yes |
| Basilisk V3 Pro 35K | 00CC | 00CD | — | 1F | Yes |
| Basilisk V3 Pro 35K Phantom Green Edition | 00D6 | 00D7 | — | 1F | Yes |
| Basilisk V3 X HyperSpeed | — | 00B9 | — | 1F | Skipped |
| Basilisk V4 Pro | 00E2 | 00E3 | — | 1F | Yes |
| Basilisk X HyperSpeed | — | 0083 | — | FF | Skipped |
| Cobra HyperSpeed | 00DA | 00DB | — | 1F | Yes |
| Cobra Pro | 00AF | 00B0 | — | 1F | Yes |
| DeathAdder V2 Pro | 007C | 007D | — | 3F | Yes |
| DeathAdder V2 X HyperSpeed | — | 009C | — | 1F | Skipped |
| DeathAdder V3 HyperSpeed | 00C4 | 00C5 | — | 1F | Yes |
| DeathAdder V3 Pro | 00B6, 00C2 | 00B7, 00C3 | — | 1F | Yes |
| DeathAdder V4 Pro | 00BE | 00BF | — | 1F | Yes |
| Lancehead | 0059 | 005A | — | 3F | Yes |
| Lancehead Wireless | 0070 | 006F | — | 1F | Yes |
| Mamba 2012 | 0024 | 0025 | — | FF | Yes |
| Mamba Chroma | 0044 | 0045 | — | FF | Yes |
| Mamba Wireless | 0073 | 0072 | — | 3F | Yes |
| Naga Epic | 001F | — | — | FF | Yes |
| Naga Epic Chroma | 003E | 003F | — | FF | Yes |
| Naga Pro | 008F | 0090 | — | 1F | Yes |
| Naga V2 HyperSpeed | — | 00B4 | — | 1F | Skipped |
| Naga V2 Pro | 00A7 | 00A8 | — | 1F | Yes |
| Naga V3 Pro | 00E7 | 00E8 | — | 1F | Yes |
| Orochi V2 | — | 0094 | 0095 | 1F | Skipped |
| Orochi V2 (2026) | — | 00E0 | — | 1F | Skipped |
| Ouroboros | 0032 | — | — | FF | Yes |
| Pro Click | 0080 | 0077 | — | 1F | Yes |
| Pro Click Mini | — | 009A | — | 1F | Skipped |
| Pro Click V2 | 00D0 | 00D1 | — | 1F | Yes |
| Pro Click V2 Vertical Edition | 00C7 | 00C8 | — | 1F | Yes |
| Viper Mini SE | 009E | 009F | — | 1F | Yes |
| Viper Ultimate | 007A | 007B | — | 3F | Yes |
| Viper V2 Pro | 00A5 | 00A6 | — | 1F | Yes |
| Viper V3 HyperSpeed | — | 00B8 | — | 1F | Skipped |
| Viper V3 Pro | 00C0 | 00C1 | — | 1F | Yes |
| Viper V3 Pro SE | 00DE | 00DF | — | 1F | Yes |
| Viper V4 Pro | 00E5 | 00E6 | — | 1F | Yes |
| HyperPolling Wireless Dongle | — | 00B3 | — | 1F | Yes |
| Mouse Dock Pro | — | 00A4 | — | 1F | Yes |

## How reports are selected

Only battery and charge-status reads are allowed. The application tries the model-specific transaction first, then the remaining IDs among `1F`, `3F` and `FF`. Responses must match the transaction, command, size and XOR checksum. A missing charging response leaves the percentage available. An empty battery (0%) and an offline mouse are different states.

Unlisted Razer USB IDs in the mouse range require a mouse HID collection, a known family name and a 90- or 91-byte feature report. Known corded-only models are skipped. The Bluetooth fallback reads a Windows device property for recognized names. The computer must expose a level and the name must identify a Razer mouse. Bluetooth data can lag behind the device.

## Protocol references

- [OpenRazer product IDs](https://github.com/openrazer/openrazer/blob/master/driver/razermouse_driver.h) and [power queries](https://github.com/openrazer/openrazer/blob/master/driver/razermouse_driver.c#L1622-L1827) informed the model mapping. The wired Basilisk V3 35K (`00CB`) has no battery.
- [OpenMouse hardware notes](https://github.com/OpenMouse-Project/mouse-protocol/blob/main/docs/razer-testing.md) cover Mouse Dock Pro and an alternate Viper Ultimate transaction.
- [Razer Battery Report device list](https://github.com/xzeldon/razer-battery-report#supported-devices) includes Basilisk V4 Pro and Naga V3 Pro. See also [OpenRazer PR 2945](https://github.com/openrazer/openrazer/pull/2945).
- [Windows device properties](https://learn.microsoft.com/en-us/windows/win32/api/cfgmgr32/nf-cfgmgr32-cm_get_devnode_propertyw) and [Bluetooth battery property notes](https://github.com/dvalfrid/rigstats/blob/main/docs/control-architecture.md) describe the Windows fallback.

## Reporting a device

Include the model, edition, connection, Windows version, app version and output of `--probe`. If no PID appears, include just the VID and PID from Device Manager. Remove serial numbers, addresses, screenshots of unrelated devices and personal paths.
