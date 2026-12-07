# WattWatch

WattWatch is a desktop dashboard for monitoring an OUKITEL P2001E Plus over your
local network. It shows battery level, input and output power, time estimates,
temperature, and the current state of the AC, USB, and DC outputs.

**Alpha · Tested on Windows with Python 3.12**

![WattWatch dashboard showing simulated telemetry](docs/dashboard.png)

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

## Using the dashboard

- The dashboard appears after the first battery report. Runtime connections go
  directly to the station over TCP port 6607.
- AC, USB, and DC are status indicators. Output settings are managed on the
  station or in its vendor app.
- Time estimates show hours and minutes. A device estimate of exactly 5,940
  minutes appears as **99 h+** with a tooltip because the exact time is unknown.
- If the station disconnects, WattWatch clears the previous readings and retries.
  If the loading screen persists, check that the station is awake and reachable
  on your LAN, then verify both values in `.env`.

## Development

Run the tests from the project root. They use simulated telemetry and require
neither a station nor device credentials.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

For bug reports, include the station model, Windows and Python versions, and
steps to reproduce. Remove credentials and private network details from logs
and screenshots. See [SECURITY.md](SECURITY.md) for security reports.

## Credits and license

The [Oukitel Power Station integration](https://github.com/bordeux/ha-oukitel-powerstation)
by Chris Bednarczyk informed WattWatch's implementation of the local device
protocol. See [third-party notices](THIRD_PARTY_NOTICES.md).

WattWatch is released under the [MIT License](LICENSE).
