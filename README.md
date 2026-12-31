# IronWatch 1.0.3

A local Linux monitoring app in an industrial amber HUD style. Includes CPU, GPU, memory, drive health, network, and system-journal views, live graphs, a searchable journal, pause/resume, JSON exports, and SMART inspection dialogs.

The interface uses the supplied gunmetal palette, JetBrains Mono, and IBM Plex Sans. Fonts are bundled for offline use; their SIL Open Font Licenses are in `static/fonts/`.

![IronWatch dashboard showing simulated hardware readings](docs/overview.png)

## Install

IronWatch runs on **Linux only**. It reads the Linux kernel's `/proc` and `/sys` files and Linux tools such as `smartctl`, so there is no Windows or macOS version. You don't need any developer tools or build steps.

| Your system | Download |
| --- | --- |
| Ubuntu, Debian, Linux Mint | **[ironwatch-linux-all.deb](https://github.com/resentfuldragon/ironwatch/releases/latest/download/ironwatch-linux-all.deb)** |
| Any other Linux (no sudo needed) | **[ironwatch-linux.tar.gz](https://github.com/resentfuldragon/ironwatch/releases/latest/download/ironwatch-linux.tar.gz)** |
| Checksums | [SHA256SUMS.txt](https://github.com/resentfuldragon/ironwatch/releases/latest/download/SHA256SUMS.txt) |

These links always fetch the newest release.

### Ubuntu / Debian / Linux Mint

1. Download **ironwatch-linux-all.deb** from the link above.
2. Double-click it, then choose **Install** in your Software Installer. Or, in a terminal, run:

   ```bash
   cd ~/Downloads
   sudo apt install ./ironwatch-linux-all.deb
   ```

3. Open your application menu, search for **IronWatch** and click the amber diamond icon.

You can delete the downloaded file afterwards. To update, install the newer `.deb` the same way.

### Any other Linux distribution (no sudo)

1. Download **ironwatch-linux.tar.gz** from the link above.
2. In a terminal, run:

   ```bash
   cd ~/Downloads
   tar -xzf ironwatch-linux.tar.gz
   cd ironwatch
   ./install.sh
   ```

3. Open your application menu and click **IronWatch**.

The installer copies the app to `~/.local/share/ironwatch` (or your `XDG_DATA_HOME`) and adds the menu entry and icon. You can delete the extracted folder afterwards. Running `./install.sh` from a newer download upgrades it.

### What you need

- **Python 3.10 or newer.** It is already installed on Ubuntu 22.04+, Debian 12+, Linux Mint 21+, Fedora and most desktop distributions. The `.deb` installs it automatically if it is missing.
- **A web browser.** IronWatch shows its dashboard in a browser. Chromium or Google Chrome opens it in a dedicated app window; otherwise your default browser opens a tab.
- **Optional:** `smartmontools` for drive-health (SMART) readings. The `.deb` recommends it, and you can also install it with `sudo apt install smartmontools`.

The installers are self-contained. Nothing is downloaded from GitHub or anywhere else during installation or while IronWatch runs; the dashboard, fonts and icon all ship inside the package. (On Debian/Ubuntu, `apt` may fetch Python or `xdg-utils` from your distribution's own servers if they are missing.)

Desktop mode picks a free local port. Closing a dedicated Chromium window stops IronWatch. With a regular browser tab, closing the tab does not stop it. No boot-time service is installed.

### Uninstall

- `.deb` install: remove **IronWatch** in your Software app, or run `sudo apt remove ironwatch`.
- No-sudo install: run

  ```bash
  python3 "${XDG_DATA_HOME:-$HOME/.local/share}/ironwatch/installer.py" --uninstall
  ```

## Real telemetry and hardware access

Live mode monitors **the Linux machine running `server.py`**, not the machine viewing a remote preview. The default server binds only to loopback. Live requests must use localhost or the bound IP address; unrecognized Host headers and cross-origin requests are rejected. The simulated preview does not expose live data and permits its hosted preview hostname. It performs read-only inspection and never requests elevated privileges, runs SMART self-tests, or modifies hardware settings.

| View | Data source | Requirements and limits |
| --- | --- | --- |
| CPU | `/proc/stat`, `/proc/cpuinfo`, load averages | Per-logical-processor utilization; the first sample establishes the counter baseline. |
| Temperatures | Linux `/sys/class/hwmon` | Readable sensors; CPU package/Core/Tctl labels are recognized. No synthetic substitutes. |
| GPU | `nvidia-smi` or AMD DRM `gpu_busy_percent` | NVIDIA name, utilization, temperature, VRAM; AMD utilization where exposed. Other metrics remain unavailable. |
| Memory | `/proc/meminfo` | In use = total minus available. Cache is reported separately. |
| Storage capacity | Root filesystem usage | Free space can exclude filesystem-reserved blocks, so used + free may be less than total. |
| Drive health | `lsblk`, `smartctl -a -j` | Install smartmontools and ensure your user can read the physical devices. Containers/VMs may hide them. |
| Network | `/proc/net/dev` | Non-loopback interface rates and counters since boot. |
| Logs | `journalctl` | Most recent 70 accessible records. Access depends on user/group permissions and journald availability. |

On Debian/Ubuntu, optional SMART tooling is installed with `sudo apt install smartmontools`. On Fedora use `sudo dnf install smartmontools`; on Arch use `sudo pacman -S smartmontools`. Device access policies vary; the app deliberately does not change them. Do not run the entire web app as root just to enable SMART.

SMART displays available temperatures, power-on hours, ATA attributes, reallocated/pending sectors, and NVMe wear/media-error indicators. Estimated life remaining is calculated from the NVMe `percentage_used` field when present. SATA wear values remain visible as raw vendor attributes; IronWatch does not guess a vendor-independent percentage. A failed SMART status is critical; reported attribute failures, reallocated/pending/offline-uncorrectable sectors, NVMe media errors, and exhausted endurance, and NVMe spare capacity below its reported threshold produce warnings. Health percentages do not predict when a drive will fail.

The overview also shows an advisory at CPU/GPU temperatures of 90°C or more, or root filesystem usage of 90% or more. These are general thresholds, not device-specific thermal limits. Missing readings are explicitly marked unavailable. Live telemetry refreshes approximately every 2 seconds; SMART and journal refresh every 30 seconds after each completed scan. History retains the latest 90 samples in memory and clears when the server restarts. Snapshots older than 10 seconds are marked stale even if the HTTP server still responds. Individual failed drive or journal refreshes clear the affected readings and retry on the next cycle. There is no background daemon or persistent database.

## Demo and preview

Choose **Explore demo mode** in the sidebar or click the telemetry source indicator in the top bar. Demo mode is clearly labeled and uses simulated readings, including a warning drive. Exported reports record the source mode.

The provided hosted design preview runs with:

```bash
./run.sh --demo-preview --host 0.0.0.0 --port 3000
```

This mode **never instantiates the host collector**. Its API returns only `{"demoOnly": true}`; all sample data is generated in the browser. Live mode cannot be enabled in this preview. The downloadable app defaults to real local telemetry.

## Run and build from source

No Python packages or build step are needed to run from a checkout:

```bash
./run.sh --desktop
```

For browser-only use, run `./run.sh` and visit `http://127.0.0.1:3000`. Use `--port 3002` if needed. `python3 install-desktop.py` adds a menu shortcut that points directly at the source folder, so you must keep that folder in place.

To build the installers yourself:

```bash
python3 packaging/build.py          # writes dist/ (needs dpkg-deb, from the dpkg package)
./packaging/smoke_test.sh           # installs both packages, starts the app, uninstalls (uses sudo for the .deb)
```

`dist/` then contains `ironwatch-linux-all.deb`, `ironwatch-linux.tar.gz`, versioned copies of both, and `SHA256SUMS.txt`.

### Releasing

The version is set in `packaging/build.py` (`VERSION`) and shown in `static/index.html` and `static/app.js`. The build refuses to run if they differ. To publish a release, update all three, merge to `main`, then push a matching tag:

```bash
git tag v1.0.4 && git push origin v1.0.4
```

`.github/workflows/release.yml` runs the tests, builds the packages, installs and launches them on clean Ubuntu 22.04 and 24.04 runners, and attaches them to the GitHub Release for that tag. It can also be re-run for an existing tag from **Actions → Publish Linux release → Run workflow**. The workflow marks where a signing step can be added later.

Third-party components bundled in the installers, and their licences, are listed in `THIRD-PARTY-LICENSES.txt`.

## Verification

```bash
python3 -m unittest discover -s tests -v
```

The Python tests cover missing/failed SMART data, warnings despite an overall SMART pass, NVMe endurance, partial NVIDIA readings, non-finite sensor values, CPU/GPU sensor separation, malformed SMART and journal responses, startup without os-release, collector recovery, snapshot age, desktop startup ordering and port allocation, live Linux counter consistency, atomic failed samples, CPU/network hot-plugging, invalid journal/SMART numbers, low NVMe spare warnings, and executable-launch fallback.

`tests/browser_check.py` provides the development browser checks. It requires Playwright and `/usr/bin/chromium`, a simulated preview at port 3000, and a live loopback instance at port 3001. `tests/browser_second_pass.py` covers restored dialog focus, nested payload validation, critical-drive styling, CPU identifiers, and server-mode transitions. `tests/http_check.py` checks loopback Host/Origin validation, preview isolation, traversal protection, and occupied ports. `tests/browser_regressions.py` additionally checks focus retention, partial GPU visibility, unknown routes, stale snapshots, and recovery from malformed responses. The full browser suite covers all seven views at four viewport sizes, SMART dialogs, pause, graph ranges, log filtering, downloads, live/demo switching, disconnected/recovered states, warning thresholds, and escaped log text.

This build was tested in a Linux cloud VM. Real CPU, memory, storage, and network reads were verified. Physical SMART and GPU hardware were not exposed there; their parsers and unavailable states were tested. The `.desktop` entry and dedicated-window launcher are provided for use on your Linux desktop.
