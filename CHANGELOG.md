# Release notes

## 1.2.0

- The dashboard shows a separate product image for each of the 41 mouse profiles, the HyperPolling Wireless Dongle and the Mouse Dock Pro.
- Changing the selection updates the photo immediately. Both Windows builds include the images for offline use. Unknown devices retain the generic illustration.

## 1.1.0

- View the live battery percentage, connection, charging state and last update in a new desktop window. Switch between detected mouse models from the model selector.
- Adjust refresh timing, alerts and language directly in the window. Windows saves your choices locally.
- Click the tray icon to reopen the window. Use **F5** to refresh, **Esc** to hide or `--tray` to start in the background.
- Both the standalone EXE and the extracted ZIP include the dashboard.

## 1.0.1

- The Windows executable and its shortcuts have a dedicated mouse-and-battery icon.
- Both READMEs show an animated preview of the four tray states and list the 41 mouse profiles by family.
- The tray still displays the current battery percentage.

## 1.0.0

First mouse-only release for Windows x64. The app reads the battery using USB HID or a battery level already available in Windows. Each mouse model gets a tray icon, charging indication where available, and optional low-battery alerts at 20% and 10%.

- **RazerMouseBattery.exe** is the single-file build.
- **RazerMouseBattery-folder-x64.zip** runs from an extracted folder without unpacking the app on every launch.
- **SHA256SUMS.txt** contains the checksums of both downloads.

Hardware verified with a DeathAdder V3 Pro over USB. Other profiles were tested with simulated reports. Bluetooth support is experimental. See the [compatibility table](docs/compatibility.md) for product IDs and limitations.

Builds are unsigned. The project is distributed under the MIT license.
