#!/usr/bin/env bash
# Build the Android app with the whole course inside: bash tools/app/build.sh [debug|release]
#
# 1. the web, built for the app (no service worker, course read from /curso inside the app)
# 2. the course snapshot from the API's own router (tools/app/snapshot.py)
# 3. Capacitor copies it into apps/android/android and Gradle builds the APK
# Needs Java 21 and the Android SDK (ANDROID_HOME, default ~/Android/Sdk). The release build is signed when the key
# described in apps/android/README.md exists; otherwise it comes out unsigned.
set -euo pipefail
mode="${1:-release}"
root="$(cd "$(dirname "$0")/../.." && pwd)"
export ANDROID_HOME="${ANDROID_HOME:-$HOME/Android/Sdk}"
export COREPACK_ENABLE_DOWNLOAD_PROMPT=0
# pnpm when it is on PATH (CI), else the one corepack pins from package.json
if command -v pnpm >/dev/null; then pnpm=(pnpm); else pnpm=(corepack pnpm); fi

cd "$root/apps/web"
rm -rf dist-app
# The API only when asked for by name: never the localhost one a developer has in apps/web/.env
PUBLIC_API_URL="${PUBLIC_API_URL:-}" PUBLIC_COURSE_URL=/curso PUBLIC_APP=1 "${pnpm[@]}" exec astro build --outDir dist-app
cd "$root"
uv run python tools/app/snapshot.py apps/web/dist-app/curso

cd "$root/apps/android"
"${pnpm[@]}" exec cap sync android
cd android
task="assemble${mode^}"
./gradlew --no-daemon -q "$task"
apk="$(ls app/build/outputs/apk/"$mode"/*.apk)"
mkdir -p "$root/apps/android/dist"
version="$(sed -n 's/.*versionName "\(.*\)"/\1/p' app/build.gradle)"
out="$root/apps/android/dist/free-english-$version-$mode.apk"
cp "$apk" "$out"
echo "$out"
