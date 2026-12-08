# Third-party notices

The [Oukitel Power Station Home Assistant integration](https://github.com/bordeux/ha-oukitel-powerstation)
is the reference for WattWatch's local protocol, packet framing, and telemetry
handling. Its copyright and license notice follows.

## Oukitel Power Station Home Assistant integration

MIT License

Copyright (c) 2026 Chris Bednarczyk

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

## Windows portable distribution

The portable distribution dynamically loads unmodified Qt, PySide6, and
Shiboken libraries under LGPL-3.0. The replaceable libraries and plugins are in
the executable's accompanying _internal folder. The archive includes the GNU
license texts. Issue reports for WattWatch belong in the WattWatch repository.

- [Qt 6.12.1 corresponding source archives](https://download.qt.io/official_releases/qt/6.12/6.12.1/single/)
- [PySide6 and Shiboken source on Qt Code Review](https://code.qt.io/cgit/pyside/pyside-setup.git/)
- [Qt licensing information](https://www.qt.io/development/open-source-lgpl-obligations)

The bundle also includes Python, cryptography, python-dotenv and their runtime
dependencies. Package notices collected by the build are in the licenses folder.
