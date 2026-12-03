#!/usr/bin/env bash
# Build a side-loadable LibroLab APK on macOS or Linux.
# Mirrors android/build-apk.ps1. Requires Android SDK build-tools and a JDK 8+.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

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
BUILD_TOOLS="$SDK/build-tools/$BUILD_TOOLS_VERSION"
PLATFORM="${ANDROID_PLATFORM:-android-36}"
PLATFORM_JAR="$SDK/platforms/$PLATFORM/android.jar"

for tool in aapt d8 zipalign apksigner; do
  if [[ ! -x "$BUILD_TOOLS/$tool" ]]; then
    echo "Required Android build tool not found: $BUILD_TOOLS/$tool" >&2
    exit 1
  fi
done
for tool in javac keytool jar; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    echo "Required JDK tool not found in PATH: $tool" >&2
    exit 1
  fi
done
if [[ ! -f "$PLATFORM_JAR" ]]; then
  echo "Android platform jar not found: $PLATFORM_JAR" >&2
  exit 1
fi

BUILD="$SCRIPT_DIR/build"
ASSETS="$BUILD/assets"
CLASSES="$BUILD/classes"
DEX="$BUILD/dex"
APK_UNSIGNED="$BUILD/LibroLab-unsigned.apk"
APK_ALIGNED="$BUILD/LibroLab-aligned.apk"
APK="$BUILD/LibroLab.apk"
KEYSTORE="$BUILD/librolab-test.keystore"

PASSWORD="${LIBROLAB_KEYSTORE_PASSWORD:-}"
if [[ -z "$PASSWORD" ]]; then
  echo "LIBROLAB_KEYSTORE_PASSWORD is not set; using the local test key password." >&2
  PASSWORD="librolab-local-test"
fi

mkdir -p "$ASSETS" "$CLASSES" "$DEX"
rm -rf "$ASSETS"/* "$CLASSES"/* "$DEX"/*
rm -f "$APK_UNSIGNED" "$APK_ALIGNED" "$APK" "$APK.idsig"

copy_asset() {
  cp -R "$PROJECT_ROOT/$1" "$ASSETS/"
}

copy_asset index.html
copy_asset app.js
copy_asset api-config.js
copy_asset manifest.webmanifest
copy_asset sw.js
copy_asset icons
copy_asset brand
copy_asset three.min.js
copy_asset three-scene.js
copy_asset cover-wild.jpg
copy_asset cover-design.jpg
copy_asset cover-algorithms.jpg
copy_asset cover-money.jpg

javac -source 8 -target 8 -classpath "$PLATFORM_JAR" -d "$CLASSES" \
  "$SCRIPT_DIR/src/app/librolab/mobile/MainActivity.java"

CLASS_FILES=()
while IFS= read -r -d '' file; do
  CLASS_FILES+=("$file")
done < <(find "$CLASSES" -type f -name '*.class' -print0)
"$BUILD_TOOLS/d8" --min-api 23 --lib "$PLATFORM_JAR" --output "$DEX" "${CLASS_FILES[@]}"

"$BUILD_TOOLS/aapt" package -f \
  -M "$SCRIPT_DIR/AndroidManifest.xml" \
  -I "$PLATFORM_JAR" \
  -S "$SCRIPT_DIR/res" \
  -A "$ASSETS" \
  -F "$APK_UNSIGNED"

jar uf "$APK_UNSIGNED" -C "$DEX" classes.dex

if [[ ! -f "$KEYSTORE" ]]; then
  keytool -genkeypair -v -keystore "$KEYSTORE" -storepass "$PASSWORD" \
    -alias librolab -keypass "$PASSWORD" -keyalg RSA -keysize 2048 \
    -validity 10000 -dname "CN=LibroLab Local Test, OU=Development, O=LibroLab, C=IN"
fi

"$BUILD_TOOLS/zipalign" -f 4 "$APK_UNSIGNED" "$APK_ALIGNED"
"$BUILD_TOOLS/apksigner" sign --ks "$KEYSTORE" \
  --ks-pass "pass:$PASSWORD" --key-pass "pass:$PASSWORD" \
  --out "$APK" "$APK_ALIGNED"
"$BUILD_TOOLS/apksigner" verify --verbose "$APK"

echo "APK created: $APK"
