# IronWatch 1.0.2 — second bug-fix pass

- Make sampling transactional: failed reads no longer advance the freshness timestamp, history, CPU baselines, or network counters.
- Drop baselines for removed interfaces, and preserve Linux logical CPU identifiers across hot-plug changes.
- Reject invalid journal timestamps and sanitize non-finite vendor SMART values before serialization.
- Warn when NVMe available spare falls below the drive's reported threshold, including when overall SMART passes.
- Recover from Chromium executable-launch failures through the default browser; provide a usable URL if no browser opens. Report occupied/invalid ports cleanly.
- Reject unrecognized Host and cross-origin headers for live telemetry, protecting the loopback service from browser DNS-rebinding access. The simulated preview remains accessible without exposing host data.
- Validate nested telemetry fields before replacing the last good display.
- Restore focus after closing a drive dialog whose original trigger was replaced during refresh, preserve unchanged inspection content and scroll, and give the dialog an accessible name.
- Render failed-drive life bars in critical red, rather than healthy green.
- Recover when a running endpoint switches between simulated-preview and live modes.

Verification: 25 Python tests, five second-pass browser regressions, six prior browser regressions, HTTP integration checks, and the full seven-view/four-viewport browser suite. The seven new Python regressions and five new browser regressions were reproduced on the previous implementation before fixes. Hardware and native-desktop limitations below still apply.

---

# IronWatch 1.0.1 — bug-fix pass

## Collector and diagnostic accuracy

- Preserve valid NVIDIA readings when another field reports N/A; reject non-finite values before JSON serialization.
- Handle null/malformed SMART sections and individual journal records without stopping refreshes.
- Keep drive and log refreshes independent and retry after failures; clear affected stale data instead of retaining an old healthy scan.
- Warn on ATA offline-uncorrectable sectors even when overall SMART reports a pass.
- Use hwmon device identity to distinguish CPU sensors from GPU core temperatures.
- Parse older lsblk string rotational flags correctly, so an SSD with ROTA="0" is not labeled an HDD.
- Start successfully on Linux installations without os-release metadata.
- Bound CPU utilization to 0–100% when Linux idle/iowait counters regress.
- Report snapshot age so a responsive HTTP server cannot disguise a stalled sampler.

## Dashboard

- Keep keyboard focus and log-filter controls stable during two-second refreshes.
- Display partial GPU readings even when utilization is unavailable.
- Mark incomplete GPU temperature coverage as limited visibility.
- Label stale streams and retain automatic recovery after an invalid response.
- Validate route names against own properties and fall back to Overview.
- Clear removed-drive details instead of showing a stale inspection indefinitely.

## Desktop startup

- Select a free port in desktop mode to avoid the fixed-port collision.
- Start serving before launching either the dedicated window or default browser.
- Close the HTTP listener on exit; fall back if Chromium exits unsuccessfully.
- Escape Desktop Entry paths through both parsing layers, including literal percent signs.

## Verification

18 Python tests passed. Eight collector regression tests were first run against the previous implementation and reproduced their failures before being fixed. Browser regression tests reproduced focus loss, stale-live labels, and hidden partial GPU readings before fixes. The final checks cover all seven views, four viewport sizes, dialogs, filters, exports, pause/resume, malformed response recovery, and connection recovery.

Tests ran on a Linux cloud VM. Physical SMART and GPU hardware remain unverified; recorded/synthetic responses and unavailable states cover those code paths. Desktop startup was tested with mocked browser launch, not a physical Linux desktop session.
