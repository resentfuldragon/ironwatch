IronWatch {VERSION}: Linux installers

An industrial amber dashboard for local Linux CPU, GPU, memory, storage, SMART drive health, network and journal monitoring.

**Downloads** (these links always fetch the newest release):
- **Ubuntu, Debian, Linux Mint:** [`ironwatch-linux-all.deb`](https://github.com/resentfuldragon/ironwatch/releases/latest/download/ironwatch-linux-all.deb). Open it with Software Install, or run `sudo apt install ./ironwatch-linux-all.deb`.
- **Any other Linux distribution (no sudo):** [`ironwatch-linux.tar.gz`](https://github.com/resentfuldragon/ironwatch/releases/latest/download/ironwatch-linux.tar.gz). Extract it, then run `./install.sh`.
- Both add an IronWatch entry with its icon to your application menu. You can delete the download afterwards.
- SHA-256 checksums: [`SHA256SUMS.txt`](https://github.com/resentfuldragon/ironwatch/releases/latest/download/SHA256SUMS.txt). Versioned copies (`ironwatch_{VERSION}_all.deb`, `ironwatch-{VERSION}-linux.tar.gz`) are attached too.

Requires Linux with Python 3.10+, which is preinstalled on Ubuntu 22.04+, Debian 12+ and Mint 21+, and a web browser. Chromium/Chrome gives a dedicated app window. SMART readings need smartmontools. IronWatch is Linux-only, so there is no Windows or macOS build. The installers are self-contained: nothing is downloaded during installation or while the app runs.

Each release is tested before publishing. The tests install both packages on clean Ubuntu 22.04 and 24.04 runners, start the app and check that it serves live telemetry, then uninstall.
