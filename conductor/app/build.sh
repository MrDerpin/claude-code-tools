#!/bin/bash
# Builds Conductor.app (menu bar item + dashboard) from Conductor.swift, then restarts it.
# Usage: bash build.sh [install folder]   (default: /Applications/Claude Apps)
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
TOOL="$(cd "$DIR/.." && pwd)"
DEST="${1:-/Applications/Claude Apps}"
APP="$DEST/Conductor.app"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
# -target pins macOS 13 so the app opens on this Mac (swiftc otherwise targets the newest macOS)
swiftc -O -parse-as-library -target "$(uname -m)-apple-macos13.0" "$DIR/Conductor.swift" \
  -framework AppKit -framework SwiftUI -framework Charts -o "$APP/Contents/MacOS/Conductor"

# App icon: the little Claude figure, rendered by the app itself
ICONSET="$(mktemp -d)/Conductor.iconset"; mkdir -p "$ICONSET"
for s in 16 32 128 256 512; do
  "$APP/Contents/MacOS/Conductor" --icon "$ICONSET/icon_${s}x${s}.png" "$s"
  "$APP/Contents/MacOS/Conductor" --icon "$ICONSET/icon_${s}x${s}@2x.png" "$((s * 2))"
done
iconutil -c icns "$ICONSET" -o "$APP/Contents/Resources/Conductor.icns"

cat > "$APP/Contents/Info.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>Conductor</string>
  <key>CFBundleIdentifier</key><string>com.claudetools.conductor</string>
  <key>CFBundleExecutable</key><string>Conductor</string>
  <key>CFBundleIconFile</key><string>Conductor</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>1.0</string>
  <key>CFBundleDocumentTypes</key><array><dict>
    <key>CFBundleTypeName</key><string>Any file</string><key>CFBundleTypeRole</key><string>Viewer</string>
    <key>LSHandlerRank</key><string>None</string>
    <key>LSItemContentTypes</key><array><string>public.item</string></array>
  </dict></array>
  <key>ToolFolder</key><string>$TOOL</string>
  <key>NSAppleEventsUsageDescription</key><string>Conductor opens and focuses Terminal windows for the Conductor session.</string>
</dict>
</plist>
EOF
codesign --force -s - "$APP" >/dev/null 2>&1 || true
pkill -x Conductor 2>/dev/null || true
sleep 1
open "$APP"
echo "Built and started: $APP"
