#!/usr/bin/env bash
# Build the Android app with the whole course inside: bash tools/app/build.sh [debug|release|bundle]
# bundle is the signed .aab Google Play asks for; the other two are installable APKs.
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
# Accounts, premium practice and the site's own files mean nothing inside the app without an API.
if [ -z "${PUBLIC_API_URL:-}" ]; then rm -rf apps/web/dist-app/{cuenta,practicar}; fi
rm -f apps/web/dist-app/{sw.js,CNAME}
# The app's name is the one on Google Play, which refuses the word "free"; the project and the web keep theirs.
name="$(cat apps/android/store/es-ES/title.txt)"
grep -rlE 'free (<b>)?english' --include=*.html --include=*.js --include=*.webmanifest apps/web/dist-app |
  xargs sed -i "s/free english/$name/g; s#free <b>english</b>#$name#g"
uv run python tools/app/snapshot.py apps/web/dist-app/curso

cd "$root/apps/android"
"${pnpm[@]}" exec cap sync android
cd android
if [ "$mode" = bundle ]; then
  kind=release task=bundleRelease built="app/build/outputs/bundle/release/*.aab" ext=aab
else
  kind="$mode" task="assemble${mode^}" built="app/build/outputs/apk/$mode/*.apk" ext=apk
fi
./gradlew --no-daemon -q "$task"
# shellcheck disable=SC2086 # the pattern has to expand
builtfile="$(ls $built)"
mkdir -p "$root/apps/android/dist"
version="$(sed -n 's/.*versionName "\(.*\)"/\1/p' app/build.gradle)"
out="$root/apps/android/dist/free-english-$version-$kind.$ext"
cp "$builtfile" "$out"
echo "$out"
