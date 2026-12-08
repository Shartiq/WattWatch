# Run WattWatch on Windows

1. Extract the complete zip to a folder you own.
2. Open WattWatch.exe from that folder.
3. In setup, enter your OUKITEL P2001E Plus address and its device authKey.
   WattWatch can send a bounded LAN discovery probe at your request.
4. Test the connection, then finish setup to open the dashboard.

Windows x64 is the target. Keep the _internal folder together with the
executable. The bundle contains its Python runtime and Qt libraries.

Setup saves the device credential in Windows Credential Manager. WattWatch
stores history in your local application data directory. Use Settings to
reconfigure the device, change the history retention period or export data.

Turning off AC can remove power from this PC. Check the power source first.
Automatic Windows hibernation and shutdown are optional, disabled initially
and require confirmation. Use --dry-run to preview power protection actions.

For help and source code, visit [WattWatch on GitHub](https://github.com/Shartiq/WattWatch).
See THIRD_PARTY_NOTICES.md and the licenses directory for the bundled libraries.
