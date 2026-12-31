#!/usr/bin/env bash
# Install the built Linux packages from dist/, start IronWatch headless, check it
# answers, then remove it again. Used by the release workflow and for local checks.
# Needs: python3, curl, and (for the .deb part) sudo + apt-get.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
DIST=$PWD/dist
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT

wait_for_app() { # $1 = port
  for _ in $(seq 1 40); do
    if curl -fsS "http://127.0.0.1:$1/" -o "$WORK/index.html" 2>/dev/null; then
      grep -q 'IronWatch' "$WORK/index.html"
      curl -fsS "http://127.0.0.1:$1/api/telemetry" -o "$WORK/telemetry.json"
      python3 -c 'import json,sys; json.load(open(sys.argv[1]))' "$WORK/telemetry.json"
      return 0
    fi
    sleep 0.5
  done
  echo "IronWatch did not answer on port $1" >&2
  return 1
}

run_headless() { # $1 = server.py path, $2 = port
  python3 "$1" --port "$2" >"$WORK/server.log" 2>&1 &
  local pid=$!
  if ! wait_for_app "$2"; then cat "$WORK/server.log" >&2; kill "$pid"; return 1; fi
  kill "$pid"; wait "$pid" 2>/dev/null || true
  echo "  started and served the dashboard and live telemetry on port $2"
}

echo "== Checksums"
(cd "$DIST" && sha256sum -c SHA256SUMS.txt)

echo "== Portable archive (no sudo): ironwatch-linux.tar.gz"
mkdir -p "$WORK/download" "$WORK/data"
tar -xzf "$DIST/ironwatch-linux.tar.gz" -C "$WORK/download"
(cd "$WORK/download/ironwatch" && XDG_DATA_HOME="$WORK/data" ./install.sh)
test -f "$WORK/data/ironwatch/server.py"
test -f "$WORK/data/ironwatch/static/icon.svg"
test -f "$WORK/data/ironwatch/THIRD-PARTY-LICENSES.txt"
grep -q '^Icon=.*icon.svg' "$WORK/data/applications/ironwatch.desktop"
grep -q '^Exec=python3 .*server.py.* --desktop' "$WORK/data/applications/ironwatch.desktop"
rm -rf "$WORK/download"   # the installed copy must not depend on the download folder
run_headless "$WORK/data/ironwatch/server.py" 38471
XDG_DATA_HOME="$WORK/data" python3 "$WORK/data/ironwatch/installer.py" --uninstall
test ! -e "$WORK/data/ironwatch" && test ! -e "$WORK/data/applications/ironwatch.desktop"
echo "  installed, ran and uninstalled cleanly"

if [ "${SKIP_DEB:-0}" = 1 ]; then echo "== Skipping .deb (SKIP_DEB=1)"; exit 0; fi
echo "== Debian package: ironwatch-linux-all.deb"
SUDO=; [ "$(id -u)" = 0 ] || SUDO=sudo
cp "$DIST/ironwatch-linux-all.deb" "$WORK/ironwatch-linux-all.deb"
chmod 644 "$WORK/ironwatch-linux-all.deb"; chmod 755 "$WORK"
$SUDO env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "$WORK/ironwatch-linux-all.deb"
dpkg -s ironwatch | grep -E '^(Status|Version):'
test -x /usr/bin/ironwatch
sh -n /usr/bin/ironwatch
test -f /usr/share/applications/ironwatch.desktop
test -f /usr/share/icons/hicolor/scalable/apps/ironwatch.svg
test -f /usr/share/doc/ironwatch/copyright
if command -v desktop-file-validate >/dev/null; then desktop-file-validate /usr/share/applications/ironwatch.desktop; fi
run_headless /usr/lib/ironwatch/server.py 38472
$SUDO env DEBIAN_FRONTEND=noninteractive apt-get remove -y ironwatch
test ! -e /usr/lib/ironwatch && test ! -e /usr/bin/ironwatch
echo "  installed, ran and removed cleanly"
echo "== All Linux installer smoke tests passed"
