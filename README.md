# Razer Mouse Battery

Check your Razer mouse battery in a Windows desktop window or directly in the system tray. The Windows builds run without Synapse, administrator rights or a separate Python installation.

[Русский](README.ru.md) · [Supported mouse models](#supported-mouse-models) · [MIT license](LICENSE)

![The dashboard shows the mouse model, charge, connection, update time and preferences.](docs/dashboard.png)

## Get started

1. Open **Releases** and download **RazerMouseBattery.exe** for Windows x64. If your temporary directory is unavailable, choose **RazerMouseBattery-folder-x64.zip** and extract the entire folder.
2. Run **RazerMouseBattery.exe**. Use the arrow next to the model to switch between connected mice. The photo changes with the selected model, even offline. The app shows a standard finish for each profile. It cannot detect the shell color.
3. Use **Refresh** or **F5** for a fresh reading. Change the interval, low battery alerts and language in the window. Preferences are saved locally in `%LOCALAPPDATA%\RazerMouseBattery\settings.json`.
4. Close the window or press **Esc** to keep monitoring in the tray. Click the tray icon to reopen and refresh. To exit, right-click the icon and choose **Quit**.

![Animated preview of four tray states. A green bar shows battery power, a lightning bolt marks charging, a red bar marks low battery, and a question mark indicates sleep.](docs/tray.gif)

The default interval is 60 seconds. Alerts fire once at **20%** and **10%**, then reset at **25%**. Charging suppresses alerts when the device reports that state. Last-seen values last until exit. For a quiet start at sign-in, place a shortcut with the `--tray` argument in `shell:startup`.

## Supported mouse models

The app includes battery-reading profiles for these **41 Razer mouse models and editions**.

| Family | Models |
|---|---|
| Atheris | Atheris |
| Basilisk | Basilisk Mobile, Basilisk Ultimate, Basilisk V3 Pro, Basilisk V3 Pro 35K, Basilisk V3 Pro 35K Phantom Green Edition, Basilisk V3 X HyperSpeed, Basilisk V4 Pro, Basilisk X HyperSpeed |
| Cobra | Cobra HyperSpeed, Cobra Pro |
| DeathAdder | DeathAdder V2 Pro, DeathAdder V2 X HyperSpeed, DeathAdder V3 HyperSpeed, DeathAdder V3 Pro, DeathAdder V4 Pro |
| Lancehead | Lancehead, Lancehead Wireless |
| Mamba | Mamba 2012, Mamba Chroma, Mamba Wireless |
| Naga | Naga Epic, Naga Epic Chroma, Naga Pro, Naga V2 HyperSpeed, Naga V2 Pro, Naga V3 Pro |
| Orochi | Orochi V2, Orochi V2 (2026) |
| Ouroboros | Ouroboros |
| Pro Click | Pro Click, Pro Click Mini, Pro Click V2, Pro Click V2 Vertical Edition |
| Viper | Viper Mini SE, Viper Ultimate, Viper V2 Pro, Viper V3 HyperSpeed, Viper V3 Pro, Viper V3 Pro SE, Viper V4 Pro |

**Hardware verified** · DeathAdder V3 Pro over USB. The other profiles were checked with simulated HID reports. For Bluetooth, Windows must report the mouse's battery level.

**Accessories with separate profiles** · HyperPolling Wireless Dongle and Mouse Dock Pro.

The [compatibility table](docs/compatibility.md) lists the supported connection types, product IDs, charging support and protocol sources.

- One icon per model. The cable takes priority when the same model responds on two links. Identical mice share an icon.
- An offline mouse shows **?**. The tooltip keeps the last successful percentage and time when available.
- Some mice only report the percentage. A missing lightning bolt alone does not establish a charging state.
- Fixed-cable mice have no battery. Newer models with a recognized family name and a compatible HID mouse collection can work before they get a dedicated profile.

To report a missing device, use the **Mouse compatibility** issue form.

## Command line

```powershell
.\RazerMouseBattery.exe --once
.\RazerMouseBattery.exe --probe
.\RazerMouseBattery.exe --list
.\RazerMouseBattery.exe --tray
.\RazerMouseBattery.exe --interval 30 --no-alerts --lang en
```

`--once` returns 0 if at least one mouse reports a level and 1 otherwise. `--probe` prints model and protocol details without HID paths or serial numbers. Use `python razer_mouse.py --probe` for redirected output. The EXE uses the parent console when available.

The interval accepts 5–86400 seconds. The first launch follows the Windows language. Command-line options override saved preferences for the current launch. Opening the app again brings back the existing window. Use `--tray` to start hidden or refresh the running app in the background.

## Build from source

On Windows x64 with Python 3.13 or 3.14, run these commands from the repository root.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-build.txt
.\build.ps1
.\build.ps1 -Folder
```

Both builds run the tests and EXE self-check. Use `.\package.ps1` to build both variants and generate the release ZIP and checksums in `dist`. Run the app from source with `python razer_mouse.py` or run only the tests with `python -m unittest discover -s tests -v`. The dashboard uses Tkinter and Pillow. Use a standard Windows Python installation with Tcl/Tk enabled. PyInstaller is only needed for packaging.

This independent project is not affiliated with Razer. Brand names identify compatible hardware. See [product image credits](docs/product-images.md) for sources and attribution.
