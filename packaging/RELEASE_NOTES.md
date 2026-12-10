IronWatch 1.0.2 — Linux installers

An industrial amber dashboard for local Linux CPU, GPU, memory, storage, SMART drive health, network, and journal monitoring.

Downloads:
- Ubuntu, Debian, Linux Mint: install `ironwatch_1.0.2_all.deb` through Software Install or `sudo apt install ./ironwatch_1.0.2_all.deb`.
- Other Linux distributions: extract `ironwatch-1.0.2-linux.tar.gz`, then run `./install.sh` without sudo.
- Both methods add the IronWatch application-menu icon. Download/extraction folders can be deleted after installation.
- SHA-256 hashes are provided in `SHA256SUMS`.

Requires Linux, Python 3.10+, and a modern browser. Chromium/Chrome provides a dedicated app window; other browsers use a regular tab. SMART readings require smartmontools and device permissions. IronWatch does not elevate privileges or modify hardware settings.

Includes the fixes from both bug passes. Verified with 28 Python tests, installer upgrade/removal checks, extracted-package checks, and reproducible package hashes. Existing dashboard checks cover seven views and four viewport sizes. Physical GPU/SMART devices were not available in the development VM.
