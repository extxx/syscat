#!/usr/bin/env bash

set -euo pipefail

# Resolve the project root regardless of the working directory.
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT_DIR"

APP_NAME="SysCat"
DIST_DIR="$ROOT_DIR/dist"
APP_PATH="$DIST_DIR/$APP_NAME.app"
BACKGROUND="$ROOT_DIR/packaging/macos/dmg_background.png"
ICON="$ROOT_DIR/src/syscat/assets/app_icon.icns"

# Validate requirements.
if ! command -v create-dmg >/dev/null 2>&1; then
    echo "Error: create-dmg is not installed."
    echo "Install it using: brew install create-dmg"
    exit 1
fi

if [[ ! -d "$APP_PATH" ]]; then
    echo "Error: SysCat.app was not found."
    echo "Build it using: uv run pyinstaller --clean --noconfirm SysCat.spec"
    exit 1
fi

if [[ ! -f "$BACKGROUND" || ! -f "$ICON" ]]; then
    echo "Error: Missing packaging assets."
    exit 1
fi

# Read the version directly from the application bundle.
VERSION=$(/usr/libexec/PlistBuddy \
    -c "Print :CFBundleShortVersionString" \
    "$APP_PATH/Contents/Info.plist")

DMG_NAME="$APP_NAME-v$VERSION-macos-arm64.dmg"
DMG_PATH="$DIST_DIR/$DMG_NAME"

echo "Building $APP_NAME v$VERSION..."

# Verify the application signature.
codesign --verify --deep --strict "$APP_PATH"

# Create a temporary workspace.
WORK_DIR="$(mktemp -d "$DIST_DIR/.dmg-build.XXXXXX")"
STAGING_DIR="$WORK_DIR/staging"

trap 'rm -rf "$WORK_DIR"' EXIT

mkdir -p "$STAGING_DIR"

# Copy the application while preserving bundle metadata.
echo "Preparing application bundle..."
ditto "$APP_PATH" "$STAGING_DIR/$APP_NAME.app"

# Create the disk image.
echo "Creating disk image..."

create-dmg \
    --volname "$APP_NAME" \
    --volicon "$ICON" \
    --background "$BACKGROUND" \
    --window-pos 200 120 \
    --window-size 800 466 \
    --icon-size 110 \
    --text-size 14 \
    --icon "$APP_NAME.app" 200 280 \
    --hide-extension "$APP_NAME.app" \
    --app-drop-link 600 280 \
    "$WORK_DIR/$DMG_NAME" \
    "$STAGING_DIR"

# Verify the disk image before replacing any previous build.
hdiutil verify "$WORK_DIR/$DMG_NAME"

mv -f "$WORK_DIR/$DMG_NAME" "$DMG_PATH"

# Generate SHA-256 checksum.
echo "Generating checksum..."

(
    cd "$DIST_DIR"
    shasum -a 256 "$DMG_NAME" > "$DMG_NAME.sha256"
)

echo ""
echo "Build completed successfully!"
echo "DMG:      $DMG_PATH"
echo "Checksum: $DMG_PATH.sha256"
echo "Size:     $(du -sh "$DMG_PATH" | cut -f1)"
