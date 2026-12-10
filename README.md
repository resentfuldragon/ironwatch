# IronWatch 1.0.2

A local Linux monitoring app in an industrial amber HUD style. Includes CPU, GPU, memory, drive health, network, and system-journal views, live graphs, a searchable journal, pause/resume, JSON exports, and SMART inspection dialogs.

The interface uses the supplied gunmetal palette, JetBrains Mono, and IBM Plex Sans. Fonts are bundled for offline use; their SIL Open Font Licenses are in `static/fonts/`.

![IronWatch dashboard showing simulated hardware readings](docs/overview.png)

## Install

### Ubuntu / Debian / Linux Mint

1. Download **[ironwatch_1.0.2_all.deb](https://github.com/resentfuldragon/ironwatch/releases/download/v1.0.2/ironwatch_1.0.2_all.deb)**.
2. Open it with your Software Installer and choose **Install**, or run:

   ```bash
   cd ~/Downloads
   sudo apt install ./ironwatch_1.0.2_all.deb
   ```

3. Open your application menu, search for **IronWatch**, and click the amber diamond icon. Pin it to your dock if you like.

Requires Python 3.10+ (for example Ubuntu 22.04+ or Debian 12+). The package installs the launcher and recommends smartmontools. You can delete the downloaded package afterward.

### Other Linux distributions

Install Python 3.10+ and a modern web browser, then download **[ironwatch-1.0.2-linux.tar.gz](https://github.com/resentfuldragon/ironwatch/releases/download/v1.0.2/ironwatch-1.0.2-linux.tar.gz)** and run:

```bash
cd ~/Downloads
tar -xzf ironwatch-1.0.2-linux.tar.gz
cd ironwatch
./install.sh
```

**No sudo needed.** The installer copies the app to `~/.local/share/ironwatch` (or your `XDG_DATA_HOME`) and adds its application-menu icon. You can delete the extracted download afterward. Running the installer again upgrades the managed installation.

Chromium or Google Chrome opens a dedicated app window. Otherwise, your default browser opens. The app is a local web interface, not a GTK/Qt application. Desktop mode chooses a free port. Closing a dedicated Chromium window stops the server; with a default-browser fallback, closing the browser tab does not stop the server. No boot-time service is installed.

Checksums are available in [SHA256SUMS](https://github.com/resentfuldragon/ironwatch/releases/download/v1.0.2/SHA256SUMS).

### Uninstall

Debian package:

```bash
sudo apt remove ironwatch
```

Per-user installation:

```bash
python3 "${XDG_DATA_HOME:-$HOME/.local/share}/ironwatch/installer.py" --uninstall
```

### Run from source

No Python dependencies or build step are required:

```bash
./run.sh --desktop
```

For browser-only use, run `./run.sh` and visit `http://127.0.0.1:3000`. Use `--port 3002` if needed. `python3 install-desktop.py` remains available for a shortcut pointing directly at the source folder; that shortcut requires keeping the folder in place.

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

## Build packages

```bash
python3 packaging/build.py
```

Requires `dpkg-deb` (provided by the Debian/Ubuntu `dpkg` package). The portable archive, Debian package, and checksums are written to `dist/`. GitHub Actions runs regression checks and builds these artifacts on pushes and pull requests. Version tags publish the tested packages and their checksums as a GitHub release.

## Verification

```bash
python3 -m unittest discover -s tests -v
```

The Python tests cover missing/failed SMART data, warnings despite an overall SMART pass, NVMe endurance, partial NVIDIA readings, non-finite sensor values, CPU/GPU sensor separation, malformed SMART and journal responses, startup without os-release, collector recovery, snapshot age, desktop startup ordering and port allocation, live Linux counter consistency, atomic failed samples, CPU/network hot-plugging, invalid journal/SMART numbers, low NVMe spare warnings, and executable-launch fallback.

`tests/browser_check.py` provides the development browser checks. It requires Playwright and `/usr/bin/chromium`, a simulated preview at port 3000, and a live loopback instance at port 3001. `tests/browser_second_pass.py` covers restored dialog focus, nested payload validation, critical-drive styling, CPU identifiers, and server-mode transitions. `tests/http_check.py` checks loopback Host/Origin validation, preview isolation, traversal protection, and occupied ports. `tests/browser_regressions.py` additionally checks focus retention, partial GPU visibility, unknown routes, stale snapshots, and recovery from malformed responses. The full browser suite covers all seven views at four viewport sizes, SMART dialogs, pause, graph ranges, log filtering, downloads, live/demo switching, disconnected/recovered states, warning thresholds, and escaped log text.

This build was tested in a Linux cloud VM. Real CPU, memory, storage, and network reads were verified. Physical SMART and GPU hardware were not exposed there; their parsers and unavailable states were tested. The `.desktop` entry and dedicated-window launcher are provided for use on your Linux desktop.
