# Razer Mouse Battery

A small Windows tray app that shows the battery percentage of your Razer mouse. Works without Synapse, admin rights or a running Python installation. No account, telemetry or network access.

[Русский](README.ru.md) · [Mouse compatibility](docs/compatibility.md) · [MIT license](LICENSE)

![Four tray states rendered by the app. A green bar shows 84%, a lightning bolt marks charging at 48%, a red bar marks 9%, and a question mark indicates sleep.](docs/tray.png)

## Get started

1. Open **Releases** and download **RazerMouseBattery.exe** for Windows x64. If your temporary directory is unavailable, choose **RazerMouseBattery-folder-x64.zip** and extract the entire folder.
2. Run **RazerMouseBattery.exe**. If the icon is hidden, open the tray overflow and drag it to the taskbar.
3. Hover for the model, charge and connection. Click to refresh. Right-click for alerts or **Quit**.

The app polls every 60 seconds. Alerts fire once at **20%** and **10%**, then reset at **25%**. Charging suppresses alerts when the device reports that state. Settings and last-seen values last until exit. To start at sign-in, place a shortcut in `shell:startup`.

## Which mice work?

The current catalog has **41 mouse profiles** plus the HyperPolling Wireless Dongle and Mouse Dock Pro. It covers **76 product IDs**. We checked the DeathAdder V3 Pro over USB on actual hardware. Other profiles have simulated protocol tests. Bluetooth needs a battery level reported by Windows.

- One icon per model. The cable takes priority when the same model responds on two links. Identical mice share an icon.
- An offline mouse shows **?**. The tooltip keeps the last successful percentage and time when available.
- Some mice only report the percentage. A missing lightning bolt alone does not establish a charging state.
- Fixed-cable mice have no battery. Newer models with a recognized family name and a compatible HID mouse collection can work before they get a dedicated profile.

See [product IDs, limitations and protocol sources](docs/compatibility.md). To report a missing device, use the **Mouse compatibility** issue form.

## Command line

```powershell
.\RazerMouseBattery.exe --once
.\RazerMouseBattery.exe --probe
.\RazerMouseBattery.exe --list
.\RazerMouseBattery.exe --interval 30 --no-alerts --lang en
```

`--once` returns 0 if at least one mouse reports a level and 1 otherwise. `--probe` prints model and protocol details without HID paths or serial numbers. Use `python razer_mouse.py --probe` for redirected output. The EXE uses the parent console when available.

The interval accepts 5–86400 seconds. The UI follows the Windows language, with English and Russian available via `--lang en` or `--lang ru`. Starting another copy refreshes the running one. Quit first to change startup flags.

## Build from source

On Windows x64 with Python 3.13 or 3.14, run these commands from the repository root.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-build.txt
.\build.ps1
.\build.ps1 -Folder
```

Both builds run the tests and EXE self-check. Use `.\package.ps1` to build both variants and generate the release ZIP and checksums in `dist`. Run the app from source with `python razer_mouse.py` or run only the tests with `python -m unittest discover -s tests -v`. The app uses the Python standard library and Windows APIs. PyInstaller is only needed for packaging.

This independent project is not affiliated with Razer. Brand names identify compatible hardware.
