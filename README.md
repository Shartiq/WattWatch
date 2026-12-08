# WattWatch

WattWatch is a Windows desktop dashboard for monitoring an OUKITEL P2001E Plus
over your local network. View live readings, explore local energy history, and
control the station's AC, USB, and DC outputs from one window.

[![Tests](https://github.com/Shartiq/WattWatch/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/Shartiq/WattWatch/actions/workflows/tests.yml)
[![Release](https://img.shields.io/github/v/release/Shartiq/WattWatch?include_prereleases)](https://github.com/Shartiq/WattWatch/releases)
[![License](https://img.shields.io/badge/License-MIT-gold)](LICENSE)

**Windows desktop app · OUKITEL P2001E Plus**

![WattWatch Overview showing live battery, power, temperature, and AC, USB, and DC output states from an OUKITEL P2001E Plus](docs/dashboard.png)

## Features

- **Overview** shows battery level, input and output power, temperature, and
  time estimates in hours and minutes. The app reconnects automatically and
  clears old readings when the connection drops.
- **Output controls** wait for the station to report the requested AC, USB, or
  DC state. Controls are disabled while disconnected or while their readings
  are stale.
- **Analytics** charts battery level, power, temperature, and charging activity
  for the last 15 minutes, hour, 24 hours, or seven days. The summary shows
  coverage, average and peak power, estimated energy, and battery change.
- **Overlay and tray** give quick access to battery level, output power and
  connection status. The movable overlay supports multiple displays and an
  optional click-through mode when the tray is available.
- **Notifications** have configurable battery thresholds, connection and
  charging alerts, and an optional temperature alert.
- **Settings** saves Dark, Light or System appearance, startup preferences,
  overlay controls, history retention, and power protection preferences.

## Quick start on Windows

1. Open [Releases](https://github.com/Shartiq/WattWatch/releases) and download
   the Windows x64 portable ZIP if the release includes one. If it only has
   source archives, see [Build from source](#build-from-source).
2. Extract the complete ZIP and open `WattWatch.exe` beside its `_internal`
   folder. The portable build includes Python and Qt.
3. In the setup wizard, find the station on your LAN or enter its address.
   Enter its Base64 device authKey, run **Test connection**, and finish setup.

WattWatch uses the key you supply and stores it in Windows Credential Manager.
The [Oukitel protocol reference](https://github.com/bordeux/ha-oukitel-powerstation#how-it-works)
explains how the device key is obtained. Use **Settings → Device** to rerun setup.

## Build from source

Install Python 3.12 and run these commands in PowerShell:

```powershell
git clone https://github.com/Shartiq/WattWatch.git
cd WattWatch
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

The GUI setup also works from source. For a developer override, copy
`.env.example` to `.env` and set the values below. Explicit environment
variables take precedence over the vault, and `.env` is a fallback when no
credential is stored.

| Variable | Value |
| --- | --- |
| `OUKITEL_HOST` | The station's LAN IP address or hostname. |
| `OUKITEL_AUTHKEY` | Your station's Base64-encoded 16-byte device key. |

Keep your populated `.env` private. To build and verify the portable ZIP on
Windows:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe scripts/build_windows.py
$zip = Get-ChildItem dist/WattWatch-*-windows-x64.zip | Sort-Object LastWriteTime -Descending | Select-Object -First 1
.\scripts\check_portable.ps1 -Archive $zip.FullName
```

## Screenshots

Overview and Analytics show actual readings captured from an OUKITEL P2001E Plus
in the earlier dashboard build. The Overlay and setup screenshots show the
current app without a connected station.

| Connecting | Analytics | Settings |
| --- | --- | --- |
| ![WattWatch connecting screen](docs/loading.png) | ![WattWatch Analytics showing real telemetry in the 15-minute view](docs/analytics.png) | ![WattWatch appearance and desktop settings](docs/settings.png) |

| Overlay | First-launch setup |
| --- | --- |
| ![Overlay while disconnected](docs/overlay.png) | ![WattWatch setup welcome page](docs/setup.png) |

## Compatibility and history

- The OUKITEL P2001E Plus is the reference hardware for WattWatch. Live telemetry
  has been tested on this model. Output commands and their safety gates are
  tested with mocks. Other models have not been verified.
- Runtime connections go directly to the station on TCP port 6607. If the loading
  screen persists, check that the station is awake and reachable on your LAN,
  then verify both values in `.env`.
- A device estimate of exactly 5,940 minutes appears as **99 h+** because the
  exact time is unknown. The app hides the charge estimate when live data
  does not show charging. Zero and the maximum raw value are displayed as unknown.
- By default, the app records about every 30 seconds in a local SQLite database
  under the Windows local application data directory. Retention is opt-in.
  Settings offers CSV exports and a separate confirmation before clearing history.
- Energy estimates integrate observed power. Missing readings stay unknown, and
  disconnections appear as gaps. CSV exports may contain private telemetry.

## Output safety

**Turning off AC can immediately cut power to your computer and other plugged-in
devices.** Save your work and check the computer's power source before proceeding.
WattWatch asks you to acknowledge the risk and type `AC OFF`. You can cancel
before sending the command. WattWatch cannot detect whether a UPS or another
power source is attached.

WattWatch controls individual outputs. A command to shut down the entire station
is unverified. Use the station's own power control if you need to shut it down.

**Windows power protection is optional and off by default.** To enable an
automatic action, choose Hibernate or Shut down and approve it in Settings.
WattWatch requires fresh discharge telemetry and shows a cancellable countdown.
Charging, lost telemetry or recovering battery cancel the pending action.
Start the app with `--dry-run` to test the countdown while preventing Windows
power commands. Hibernate also depends on the PC's Windows configuration.

## Troubleshooting

- **Discovery shows no stations.** Try the station's current IP from the router
  or vendor app. Both devices must be on the same LAN and able to reach each other.
- **Setup accepts the key but times out.** Make sure the station is awake and
  TCP port 6607 is reachable. Credential errors and missing telemetry are
  reported separately by the connection test.
- **The overlay disappears in a game.** Exclusive fullscreen can hide normal
  topmost windows. Try borderless windowed mode.
- **Notifications do not appear.** Check Windows notification permissions and
  Do Not Disturb, then use **Settings → Test notification**.

## Development

Run the tests from the project root. They use simulated telemetry and require
neither a station nor device credentials.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The portable build workflow can be started manually in GitHub Actions and
produces a downloadable CI artifact. Version history is in [CHANGELOG.md](CHANGELOG.md).

For bug reports, include the station model, Windows and Python versions, and
steps to reproduce. Remove credentials and private network details from logs
and screenshots. See [SECURITY.md](SECURITY.md) for security reports.

## Roadmap

- Validate output controls on hardware with a separate power supply for the test PC.
- Validate native tray notifications and optional power actions on additional Windows systems.
- Evaluate code signing for the Windows package.
- Check compatibility with more station models as hardware becomes available.

## Credits and license

The [Oukitel Power Station integration](https://github.com/bordeux/ha-oukitel-powerstation)
by Chris Bednarczyk informed WattWatch's implementation of the local device
protocol. See [third-party notices](THIRD_PARTY_NOTICES.md).

WattWatch is released under the [MIT License](LICENSE).
