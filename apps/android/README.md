# free english for Android

On the phone and on Google Play the app is called **Inglés pieza a pieza**: Google refuses the word "free" in a name.

The Android app: the same web as `apps/web`, wrapped by [Capacitor](https://capacitorjs.com/) 8, with the whole
course inside (48 lessons, their drawings and audio). It works with no connection and no server.

> **Owner:** maintainer · **Last reviewed:** 2026-12-10

| | |
|---|---|
| Package | `com.kalexnolasco.freeenglish` |
| Version | `versionName` and `versionCode` in `android/app/build.gradle` (raise both for every release) |
| Android | 7.0 or newer (minSdk 24), built against Android 16 (SDK 36) |
| Name | `store/es-ES/title.txt`, `strings.xml` and `capacitor.config.json` (a test keeps them equal) |
| Brand | kalexnolasco: the web icon on the ink background, the sheet colour on the splash screen |

## How it works

1. The web is built with `PUBLIC_COURSE_URL=/curso` and `PUBLIC_APP=1` into `apps/web/dist-app`: it reads the
   course from files inside the app instead of the API, and registers no service worker.
2. `tools/app/snapshot.py` writes those files with the API's own course router, so they are the same answers the
   API gives (`/curriculum` → `curso/curriculum.json`, `/lessons/<id>` → `curso/lessons/<id>.json`, the drawings).
3. `cap sync` copies the result into the Gradle project, and Gradle builds the APK.

`MainActivity.java` serves each folder's `index.html` (`/leccion/`, `/practicar/`…): Capacitor's local server would
otherwise answer every such path with the home page, as single-page apps want. It also makes Android's back gesture
go back a page (on the first page it leaves the app) and gives the status bar dark icons on the light sheet.

`VoicePlugin.java` gives the web the phone's text-to-speech voice: Android's WebView has no Web Speech API, so
phrases with no recorded clip would be silent. The web uses it through `apps/web/src/scripts/voice.ts`.

Tried on an emulator (Android 16, Pixel 6 profile, 2026-12-09): home, syllabus, a lesson, the drawings, back. The emulator has no
voice installed: the voice was tried with a stand-in engine (2026-12-10), not yet with a real one.

Accounts and premium practice need the API, so the app shows them as not available until it is built with
`PUBLIC_API_URL` pointing at the live API. A new lesson reaches the app with a new APK.

## Build

You need Java 21 and the Android SDK (`ANDROID_HOME`, default `~/Android/Sdk`, with `platforms;android-36`,
`build-tools;35.0.0` and `platform-tools`), plus the repo's usual uv and pnpm.

```bash
bash tools/app/build.sh            # signed release APK in apps/android/dist/
bash tools/app/build.sh bundle     # signed .aab, what Google Play asks for
bash tools/app/build.sh debug      # debug APK, installable with the debug key
uv run python tools/app/emulator_test.py   # the release APK on a running emulator, real touches (ANDROID_SERIAL picks one)
adb install -r apps/android/dist/free-english-0.1.0-release.apk
```

The icons and splash screens come from the web icon: `uv run python tools/app/icons.py` (needs Inkscape).

## Google Play

[store/GUIA.md](store/GUIA.md) (in Spanish, like the listing) is the step-by-step guide: the account, the listing
(`store/es-ES`: texts, icon, feature graphic, screenshots), every form and the closed test. `uv run python
tools/app/store.py` redraws the graphics. The app's privacy policy is [PRIVACY.md](../../PRIVACY.md).

## Signing key

The release key never enters the repo. Gradle reads `~/.config/free-english/android-signing.properties` (or the file
named by `FREE_ENGLISH_SIGNING`):

```text
storeFile=/home/<you>/.config/free-english/android-release.jks
keyAlias=free-english
passwordFile=/home/<you>/.config/free-english/android-release.pass
```

All three files are `0600`, with a copy in the password manager. Losing the key means the app can no longer be
updated on phones that have it (or on Google Play), so keep the copy. Without the file the release build comes out
unsigned.

For the release workflow (a tag `vX.Y.Z` builds the APK on GitHub, see CONTRIBUTING.md), the same key goes into two
repository secrets, set by the maintainer in the repository settings: `ANDROID_KEYSTORE_BASE64`, the output of
`base64 -w0 android-release.jks`, and `ANDROID_KEY_PASSWORD`, the content of the `.pass` file. The workflow writes
them to the runner's temporary folder for the build and deletes them afterwards.

CI builds a debug APK on every push and pull request; download it from the run's artifacts to try a change.
