# WattWatch

WattWatch is a Windows desktop dashboard for monitoring an OUKITEL P2001E Plus
over your local network. View live readings, explore local energy history, and
control the station's AC, USB, and DC outputs from one window.

[![Tests](https://github.com/Shartiq/WattWatch/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/Shartiq/WattWatch/actions/workflows/tests.yml)

**Alpha · Windows · Python 3.12**

## Features

- **Overview** shows battery level, input and output power, temperature, and
  time estimates in hours and minutes. The app reconnects automatically and
  clears old readings when the connection drops.
- **Output controls** wait for the station to report the requested AC, USB, or
  DC state. Controls are disabled while disconnected or while their readings
  are stale.
- **Analytics** charts battery level, power, temperature, and charging activity
  for the last 15 minutes, hour, 24 hours, or seven days. The summary shows
  usable observations including average and peak power, estimated energy, and
  battery change.
- **Settings** saves your Dark, Light, or System appearance preference across
  restarts.

## Quick start

You need Python 3.12, an OUKITEL P2001E Plus reachable from your computer over the
local network, and the device-specific Base64 authKey.

In PowerShell:

```powershell
git clone https://github.com/Shartiq/WattWatch.git
cd WattWatch
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Open `.env` and set both values:

| Variable | Value |
| --- | --- |
| `OUKITEL_HOST` | The station's LAN IP address or hostname. |
| `OUKITEL_AUTHKEY` | Your station's Base64-encoded 16-byte device key. |

WattWatch uses the key you provide. The
[Oukitel Power Station reference](https://github.com/bordeux/ha-oukitel-powerstation#how-it-works)
explains where the device key comes from. Keep your populated `.env` private.

```powershell
.\.venv\Scripts\python.exe main.py
```

## Screenshots

These screenshots show the application while a station is unavailable.
Analytics starts empty and fills as the app receives telemetry.

| Connecting | Analytics | Settings (Light) |
| --- | --- | --- |
| ![WattWatch connecting screen](docs/loading.png) | ![Analytics with no station observations yet](docs/analytics.png) | ![WattWatch settings in the light theme](docs/settings.png) |

## Compatibility and history

- The OUKITEL P2001E Plus is the reference hardware for WattWatch. Live telemetry
  has been tested on this model. Output commands and their safety gates are
  tested with mocks. Other models have not been verified.
- Runtime connections go directly to the station on TCP port 6607. If the loading
  screen persists, check that the station is awake and reachable on your LAN,
  then verify both values in `.env`.
- A device estimate of exactly 5,940 minutes appears as **99 h+** because the
  exact time is unknown.
- The app records validated observations about every 30 seconds in a local
  SQLite database. Energy figures integrate observed power over time and are
  approximate. Missing readings remain unknown, and disconnections appear as gaps.

## Output safety

**Turning off AC can immediately cut power to your computer and other plugged-in
devices.** Save your work and check the computer's power source before proceeding.
WattWatch asks you to acknowledge the risk and type `AC OFF`. You can cancel
before sending the command. WattWatch cannot detect whether a UPS or another
power source is attached.

WattWatch controls individual outputs. A command to shut down the entire station
is unverified. Use the station's own power control if you need to shut it down.

## Development

Run the tests from the project root. They use simulated telemetry and require
neither a station nor device credentials.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

For bug reports, include the station model, Windows and Python versions, and
steps to reproduce. Remove credentials and private network details from logs
and screenshots. See [SECURITY.md](SECURITY.md) for security reports.

## Roadmap

- Validate output controls on hardware with a separate power supply for the test PC.
- Add a Windows build and CSV export for local history.
- Check compatibility with more station models as hardware becomes available.

## Credits and license

The [Oukitel Power Station integration](https://github.com/bordeux/ha-oukitel-powerstation)
by Chris Bednarczyk informed WattWatch's implementation of the local device
protocol. See [third-party notices](THIRD_PARTY_NOTICES.md).

WattWatch is released under the [MIT License](LICENSE).
