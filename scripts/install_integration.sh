#!/usr/bin/env bash
# Install the Strava.cz integration without HACS and restart the core.
# Run inside the "Advanced SSH & Web Terminal" add-on:
#   curl -fsSL https://raw.githubusercontent.com/Vojta01/ha-strava-cz/main/scripts/install_integration.sh | bash
set -euo pipefail

CONFIG_DIR="${CONFIG_DIR:-/config}"
TMP="$(mktemp -d)"

echo "== Strava.cz integration installer =="
echo "config dir: $CONFIG_DIR"

if ! command -v curl >/dev/null 2>&1; then
  apk add --no-cache curl >/dev/null
fi
if ! command -v tar >/dev/null 2>&1; then
  apk add --no-cache tar >/dev/null
fi

echo "downloading the integration"
curl -fsSL -o "$TMP/repo.tar.gz" \
  https://github.com/Vojta01/ha-strava-cz/archive/refs/heads/main.tar.gz
tar -xzf "$TMP/repo.tar.gz" -C "$TMP"

SRC="$TMP/ha-strava-cz-main/custom_components/strava_cz"
if [ ! -f "$SRC/manifest.json" ]; then
  echo "ERROR: manifest.json not found in the downloaded archive"
  exit 1
fi

mkdir -p "$CONFIG_DIR/custom_components"
rm -rf "$CONFIG_DIR/custom_components/strava_cz"
cp -a "$SRC" "$CONFIG_DIR/custom_components/strava_cz"

echo "installed to $CONFIG_DIR/custom_components/strava_cz"
echo "restarting Home Assistant core"
ha core restart
echo "done. Open Settings -> Devices & services -> Add integration -> Strava.cz."
