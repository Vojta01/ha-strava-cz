#!/usr/bin/env bash
# Install HACS into Home Assistant OS and restart the core.
# Run inside the "Advanced SSH & Web Terminal" add-on:
#   curl -fsSL https://raw.githubusercontent.com/Vojta01/ha-strava-cz/main/scripts/install_hacs.sh | bash
set -euo pipefail

CONFIG_DIR="${CONFIG_DIR:-/config}"
ZIP="/tmp/hacs.zip"
TMP="/tmp/hacs_extract"

echo "== HACS installer =="
echo "config dir: $CONFIG_DIR"

if ! command -v curl >/dev/null 2>&1; then
  echo "installing curl"
  apk add --no-cache curl >/dev/null
fi
if ! command -v unzip >/dev/null 2>&1; then
  echo "installing unzip"
  apk add --no-cache unzip >/dev/null
fi

echo "downloading HACS"
curl -fsSL -o "$ZIP" https://github.com/hacs/integration/releases/latest/download/hacs.zip

rm -rf "$TMP"
mkdir -p "$TMP"
unzip -q "$ZIP" -d "$TMP"

# Older HACS archives wrapped the files in hacs/. Current archives have
# manifest.json at the root. Accept both layouts.
SRC="$TMP/hacs"
if [ ! -f "$SRC/manifest.json" ]; then
  SRC="$TMP"
fi
if [ ! -f "$SRC/manifest.json" ]; then
  echo "ERROR: the archive does not contain manifest.json"
  exit 1
fi

DEST="$CONFIG_DIR/custom_components/hacs"
rm -rf "$DEST"
mkdir -p "$DEST"
cp -a "$SRC/." "$DEST/"

echo "HACS files installed in $DEST"
if command -v ha >/dev/null 2>&1; then
  echo "restarting Home Assistant core"
  ha core restart
else
  echo "ha CLI not found, restart Home Assistant manually"
fi
echo "done. Open Settings -> Devices & services -> Add integration -> HACS."
