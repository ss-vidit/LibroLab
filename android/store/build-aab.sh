#!/usr/bin/env bash
# Build and sign the LibroLab AAB on macOS or Linux.
# Mirrors android/store/build-aab.ps1. Requires Android SDK, JDK, and bundletool.jar.
set -euo pipefail

STORE="$(cd "$(dirname "$0")" && pwd)"
PROJECT="$(cd "$STORE/../.." && pwd)"
BUILD_DIR="$PROJECT/android/build"

SDK="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
if [[ -z "$SDK" ]]; then
  for candidate in "$HOME/Android/Sdk" "$HOME/Library/Android/sdk" "$HOME/android-sdk"; do
    if [[ -d "$candidate" ]]; then
      SDK="$candidate"
      break
    fi
  done
fi
if [[ -z "$SDK" || ! -d "$SDK" ]]; then
  echo "Android SDK not found. Set ANDROID_SDK_ROOT or ANDROID_HOME." >&2
  exit 1
fi

BUILD_TOOLS_VERSION="${BUILD_TOOLS_VERSION:-36.0.0}"
AAPT2="$SDK/build-tools/$BUILD_TOOLS_VERSION/aapt2"
PLATFORM="${ANDROID_PLATFORM:-android-36}"
ANDROID_JAR="$SDK/platforms/$PLATFORM/android.jar"
BUNDLETOOL="$STORE/bundletool.jar"
KEYSTORE="$STORE/librolab-release.keystore"

if [[ ! -x "$AAPT2" ]]; then
  echo "aapt2 not found: $AAPT2" >&2
  exit 1
fi
if [[ ! -f "$ANDROID_JAR" ]]; then
  echo "Android platform jar not found: $ANDROID_JAR" >&2
  exit 1
fi
if [[ ! -f "$BUNDLETOOL" ]]; then
  echo "bundletool not found: $BUNDLETOOL" >&2
  exit 1
fi
if [[ ! -f "$KEYSTORE" ]]; then
  echo "Release keystore not found: $KEYSTORE" >&2
  exit 1
fi
if ! command -v jarsigner >/dev/null 2>&1; then
  echo "jarsigner was not found in PATH." >&2
  exit 1
fi

KEYSTORE_PASS="${LIBROLAB_RELEASE_PASSWORD:-}"
if [[ -z "$KEYSTORE_PASS" ]]; then
  echo "Set LIBROLAB_RELEASE_PASSWORD before building the release AAB." >&2
  exit 1
fi

PYTHON="${PYTHON:-python3}"
if ! command -v "$PYTHON" >/dev/null 2>&1; then
  PYTHON="python"
fi
if ! command -v "$PYTHON" >/dev/null 2>&1; then
  echo "Python 3 is required to package the AAB." >&2
  exit 1
fi

echo "Building APK with current web assets..."
"$PROJECT/android/build-apk.sh"

echo "Compiling resources with aapt2..."
COMPILED="$STORE/compiled.flata"
"$AAPT2" compile --dir "$PROJECT/android/res" -o "$COMPILED"

echo "Linking proto-format manifest..."
BASE="$STORE/linked/base"
rm -rf "$STORE/linked"
mkdir -p "$BASE/res/drawable" "$BASE/res/xml" "$BASE/manifest" "$BASE/dex" "$BASE/assets"
"$AAPT2" link --proto-format --output-to-dir -o "$BASE" -I "$ANDROID_JAR" \
  --manifest "$PROJECT/android/AndroidManifest.xml" \
  --min-sdk-version 23 --target-sdk-version 35 --version-code 2 --version-name 1.1 \
  --auto-add-overlay "$COMPILED"
mv "$BASE/AndroidManifest.xml" "$BASE/manifest/AndroidManifest.xml"
cp "$BUILD_DIR/dex/classes.dex" "$BASE/dex/classes.dex"
cp -R "$BUILD_DIR/assets/." "$BASE/assets/"

echo "Zipping base module..."
MODULE_ZIP="$STORE/base.aab.zip"
rm -f "$MODULE_ZIP"
"$PYTHON" - "$BASE" "$MODULE_ZIP" <<'PY'
import os
import sys
import zipfile

base, out = sys.argv[1], sys.argv[2]
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
    for root, _, files in os.walk(base):
        for name in files:
            full = os.path.join(root, name)
            rel = os.path.relpath(full, base).replace(os.sep, "/")
            archive.write(full, rel)
PY

echo "Building and signing AAB..."
AAB="$STORE/LibroLab-release.aab"
rm -f "$AAB"
java -jar "$BUNDLETOOL" build-bundle --modules="$MODULE_ZIP" --output="$AAB"
jarsigner -keystore "$KEYSTORE" -storepass "$KEYSTORE_PASS" -keypass "$KEYSTORE_PASS" \
  -digestalg SHA-256 -sigalg SHA256withRSA "$AAB" librolab
jarsigner -verify "$AAB" >/dev/null

echo "AAB ready: $AAB"
