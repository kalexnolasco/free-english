"""Use the Android app on a running emulator as a learner would, with real touches, and say what fails.

    bash tools/app/build.sh release
    uv run python tools/app/emulator_test.py [folder for the screenshots of what fails]

It needs adb and Google's `android` CLI (ANDROID_HOME, default ~/Android/Sdk) and ONE emulator running, or the one
named in ANDROID_SERIAL (adb's own variable) when several are. Nothing else may use that emulator meanwhile. It
uninstalls the app from it first, so it refuses anything that is not an emulator.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SDK = Path(os.environ.get("ANDROID_HOME", Path.home() / "Android/Sdk"))
APP = "com.kalexnolasco.freeenglish"
APK = ROOT / "apps/android/dist/free-english-0.1.0-release.apk"
SHOTS = Path(sys.argv[1]) if len(sys.argv) > 1 else None
SERIAL = os.environ.get("ANDROID_SERIAL", "")
CHECKS: list[Callable[[], None]] = []


def check(test: Callable[[], None]) -> Callable[[], None]:
    CHECKS.append(test)
    return test


def adb(*args: str, timeout: int = 120) -> str:
    return subprocess.run([SDK / "platform-tools/adb", *args], capture_output=True, text=True, timeout=timeout, check=False).stdout.strip()


def shell(command: str) -> str:
    return adb("shell", command)


def nodes() -> list[dict]:
    """Everything with a place on the app's screen, from Android's accessibility tree (what TalkBack reads)."""
    command = [SDK / "cmdline-tools/latest/bin/android", "--no-metrics", "layout", "--flat"]
    if SERIAL:
        command.append(f"--device={SERIAL}")
    for _ in range(3):
        out = subprocess.run(command, capture_output=True, text=True, timeout=60, check=False).stdout
        start = out.find("[")
        if start < 0:
            continue
        found = []
        for window in json.loads(out[start:]):
            if window.get("package") == "com.android.systemui":
                continue
            for node in window.get("content", []):
                box = [int(n) for n in re.findall(r"-?\d+", node.get("bounds", ""))]
                if len(box) == 4 and box[2] > box[0] and box[3] > box[1]:
                    found.append({**node, "box": box, "says": f"{node.get('text', '')} {node.get('content-desc', '')}".strip()})
        return found
    raise AssertionError("Android gave no layout")


def screen() -> tuple[int, int]:
    width, height = re.findall(r"(\d+)x(\d+)", shell("wm size"))[-1]
    return int(width), int(height)


def find(what: str, exact: bool = False) -> dict | None:
    for node in nodes():
        says = node["says"]
        if (says == what) if exact else (what.lower() in says.lower()):
            return node
    return None


def see(*texts: str, wait: float = 6, any_of: bool = False) -> None:
    """Every text is on the page. Android only tells what is on the screen, so look first here, then top to bottom."""

    def missing(page: str) -> list[str]:
        lost = [t for t in texts if t.lower() not in page]
        return [] if any_of and len(lost) < len(texts) else lost

    end = time.time() + wait
    page = ""
    while time.time() < end:
        page += " | ".join(node["says"] for node in nodes()).lower()
        if not missing(page):
            return
    to_top()
    for _ in range(18):
        page += " | ".join(node["says"] for node in nodes()).lower()
        if not missing(page):
            return
        scroll(part=0.55)
    raise AssertionError(f"not seen: {missing(page)}. The page says: {page[-300:]}")


def touch(node: dict) -> None:
    """Tap the middle of a node once it has stopped moving: a touch on a page that still glides only stops it."""
    for _ in range(6):
        same = [n for n in nodes() if n["says"] == node["says"] and n.get("class") == node.get("class")]
        moved = min(same, key=lambda n: abs(n["box"][1] - node["box"][1]), default=node)
        if moved["box"] == node["box"]:
            break
        node = moved
        time.sleep(0.5)
    x0, y0, x1, y1 = node["box"]
    shell(f"input tap {(x0 + x1) // 2} {(y0 + y1) // 2}")
    time.sleep(2)


def tap(what: str, exact: bool = False, kind: str = "") -> None:
    """Touch something that is between the bars, looking for it here and then from the top of the page down."""
    _, height = screen()
    top, bottom = height * 0.13, height * 0.86
    for look in range(45):
        for node in nodes():
            _, y0, _, y1 = node["box"]
            named = node["says"] == what if exact else what.lower() in node["says"].lower()
            if named and kind in node.get("class", "") and y1 - y0 < height * 0.3 and top < (y0 + y1) / 2 < bottom:
                return touch(node)
        to_top() if look == 1 else scroll()
    raise AssertionError(f"nothing to touch: {what!r}")


def tap_bar(name: str) -> None:
    """Touch a link of the bar at the top or of the tabs at the bottom."""
    _, height = screen()
    for _ in range(8):
        for node in nodes():
            _, y0, _, y1 = node["box"]
            if node["says"].startswith(name) and y1 - y0 < height * 0.12 and (y1 < height * 0.13 or y0 > height * 0.86):
                return touch(node)
        time.sleep(1)
    raise AssertionError(f"not in the bars: {name!r}")


def scroll(up: bool = False, part: float = 0.45) -> None:
    width, height = screen()
    a, b = int(height * (0.5 + part / 2)), int(height * (0.5 - part / 2))
    if up:
        a, b = b, a
    shell(f"input swipe {width // 2} {a} {width // 2} {b} 700")
    time.sleep(1.6)  # a touch while the page still glides only stops it


def to_top() -> None:
    for _ in range(3):
        shell("input swipe 500 600 500 1900 60")
    time.sleep(1)


def back() -> None:
    shell("input keyevent 4")
    time.sleep(1.5)


def in_front() -> bool:
    return APP in shell("dumpsys activity activities | grep -m1 topResumedActivity")


def open_app(fresh: bool = False) -> None:
    if fresh:
        shell(f"pm clear {APP}")
    shell(f"am force-stop {APP}")
    shell(f"am start -W -n {APP}/.MainActivity")
    time.sleep(3)


def online(on: bool) -> None:
    for command in (f"cmd connectivity airplane-mode {'disable' if on else 'enable'}", f"svc wifi {'enable' if on else 'disable'}", f"svc data {'enable' if on else 'disable'}"):
        shell(command)
    time.sleep(4)


# ---- the checks ----------------------------------------------------------------------------------------------


@check
def opens_in_a_reasonable_time() -> None:
    shell(f"am force-stop {APP}")
    took = int(re.search(r"TotalTime: (\d+)", shell(f"am start -W -n {APP}/.MainActivity"))[1])
    see("Inglés desde cero, pieza a pieza.", "Greetings")
    assert took < 5000, f"{took} ms to open"


@check
def the_four_tabs_go_where_they_say() -> None:
    open_app(fresh=True)
    tap_bar("Repasar")
    see("Todavía no tienes palabras")
    tap_bar("Dibujos")
    see("Catálogo de dibujos", "good morning")
    tap_bar("Temario")
    see("48 de 48 lecciones")
    tap_bar("Inicio")
    see("Inglés desde cero, pieza a pieza.")


@check
def a_lesson_opens_from_the_syllabus_and_comes_apart() -> None:
    open_app(fresh=True)
    tap_bar("Temario")
    tap("Numbers 0")
    see("Cuenta del 0 al 20", "Escuchar la frase")
    tap("Despiece", exact=True)
    tap("Siguiente", exact=True)
    see("Pieza 2 de")
    tap("Anterior", exact=True)
    see("Pieza 1 de")


@check
def a_recorded_phrase_sounds_to_the_end_and_counts() -> None:
    open_app(fresh=True)
    tap("Abrir la lección completa")
    to_top()
    tap("Escuchar la frase", exact=True)
    time.sleep(6)
    see("1/6")


@check
def a_wrong_answer_fails_and_the_right_one_passes() -> None:
    open_app(fresh=True)
    tap("Abrir la lección completa")
    lesson = json.loads((ROOT / "apps/android/android/app/src/main/assets/public/curso/lessons/a1-greetings.json").read_text(encoding="utf-8"))
    first = lesson["exercises"][0]
    tap(next(o for o in first["options"] if o != first["answer"]), exact=True, kind="RadioButton")
    tap("Comprobar", exact=True)
    see("Todavía no")
    tap("Ver la respuesta", exact=True)
    see("La respuesta es")
    tap(first["answer"], exact=True, kind="RadioButton")
    tap("Comprobar", exact=True)
    see("Correcto")


@check
def typing_hides_the_tabs_and_the_answer_is_accepted() -> None:
    open_app(fresh=True)
    tap_bar("Temario")
    tap("Food and drink")
    tap("", kind="EditText")
    time.sleep(2)
    shell("input text an")
    time.sleep(1)
    assert find("Dibujos", exact=True) is None, "the tabs are over the keyboard"
    shell("input keyevent 66")
    see("Correcto", "Dibujos")
    tap_bar("Temario")


@check
def passed_lessons_bring_words_to_review() -> None:
    tap_bar("Repasar")
    see("¿Cómo se dice en inglés?", "quedan 10")
    for rating in ("No la sabía", "Me ha costado", "Bien", "Fácil"):
        to_top()
        tap("Ver la respuesta", exact=True)
        tap(rating)
    to_top()
    see("quedan 7")


@check
def what_was_done_survives_closing_the_app() -> None:
    open_app()
    see("Sigue donde lo dejaste", "Food and drink", "Repasar 6 palabras")
    tap("Seguir con la lección")
    see("Superada")


@check
def back_goes_back_and_then_leaves() -> None:
    open_app()
    tap_bar("Dibujos")
    see("Catálogo de dibujos")
    tap_bar("Repasar")
    see("¿Cómo se dice en inglés?")
    back()
    see("Catálogo de dibujos")
    back()
    see("Sigue donde lo dejaste")
    back()
    assert not in_front(), "still in the app"


@check
def the_dictation_marks_the_missing_word() -> None:
    open_app(fresh=True)
    tap_bar("Temario")
    tap("Food and drink")
    _, height = screen()
    for _ in range(30):  # bring the dictation near the top: its field has no name Android reads
        label = find("DICTADO", exact=True)
        if label and label["box"][1] < height * 0.4:
            break
        scroll()
    field = next(n for n in nodes() if n.get("class", "").endswith("EditText") and n["box"][1] > label["box"][1])
    touch(field)
    shell("input text zzz")
    shell("input keyevent 66")
    see("0 de", "palabras en su sitio")


@check
def the_pieces_go_back_and_forth() -> None:
    tap("Empezar de nuevo", exact=True)
    _, height = screen()
    chips = [
        n
        for n in nodes()
        if n.get("class", "").endswith("Button")
        and n["box"][1] > height * 0.15
        and n["says"]
        and n["says"][0].isalpha()
        and len(n["says"]) < 20
        and n["says"] not in {"Empezar de nuevo", "Otra frase", "Comprobar", "Escuchar", "Despacio", "Inicio", "Temario", "Dibujos"}
    ]
    assert len(chips) >= 3, [c["says"] for c in chips]
    for chip in chips:
        touch(chip)
    see("Casi", "¡Correcto!", any_of=True)


@check
def the_resources_open_outside() -> None:
    open_app()
    tap("Recursos para practicar")
    see("Recursos para practicar", "VOA Learning English")
    tap("News in Levels")
    time.sleep(4)
    assert not in_front(), "the resource opened inside the app"
    open_app()


@check
def a_phone_with_no_english_voice_says_how_to_get_one() -> None:
    open_app()
    tap_bar("Temario")
    tap("Weather and seasons")
    to_top()
    tap("Escuchar la frase", exact=True)
    see("Tu móvil no tiene voz en inglés")
    tap("Instalar la voz")
    assert "TextToSpeech" in shell("dumpsys activity activities | grep -m1 topResumedActivity")
    back()
    see("Weather and seasons")


@check
def slides_and_route_open_and_come_back() -> None:
    open_app()
    tap_bar("Presentaciones")
    see("Greetings")
    back()
    see("Sigue donde lo dejaste")
    tap_bar("Ruta")
    see("La ruta de")
    back()
    see("Sigue donde lo dejaste")


@check
def an_outside_link_leaves_the_app_whole() -> None:
    open_app()
    tap("CC BY-SA")
    time.sleep(4)
    assert not in_front(), "the outside page opened inside the app"
    open_app()
    see("Sigue donde lo dejaste")


@check
def the_whole_course_works_with_no_connection() -> None:
    online(False)
    try:
        assert "1 received" not in shell("ping -c 1 -W 2 8.8.8.8"), "the emulator still has a connection"
        open_app(fresh=True)
        see("Inglés desde cero, pieza a pieza.", "Greetings")
        tap_bar("Dibujos")
        see("good morning")
        tap_bar("Temario")
        tap("Everyday idioms")
        see("Escuchar la frase", "Banco de pruebas")
        tap_bar("Presentaciones")
        see("Greetings")
    finally:
        online(True)


@check
def turning_the_phone_keeps_the_page() -> None:
    open_app(fresh=True)
    tap_bar("Temario")
    tap("My family")
    see("Nombra a tu familia")
    shell("settings put system accelerometer_rotation 0; settings put system user_rotation 1")
    time.sleep(4)
    try:
        see("Nombra a tu familia")
    finally:
        shell("settings put system user_rotation 0")
        time.sleep(3)
    see("Nombra a tu familia")


@check
def big_letters_and_other_screens_still_fit() -> None:
    for name, size, density, font in (("small phone", "720x1280", 320, 1.0), ("huge letters", "1080x2400", 420, 2.0), ("tablet", "1600x2560", 320, 1.0)):
        shell(f"wm size {size}; wm density {density}; settings put system font_scale {font}")
        time.sleep(3)
        try:
            open_app(fresh=True)
            see("Inglés desde cero, pieza a pieza.")
            tap_bar("Dibujos")
            see("good morning")
            page = next(n for n in nodes() if n.get("class") == "android.webkit.WebView")
            width = int(size.split("x")[0])
            wide = [n["says"][:30] for n in nodes() if n is not page and n["box"][2] > width + 4 and n["says"]]
            if SHOTS:
                (SHOTS / f"{name.replace(' ', '-')}.png").write_bytes(subprocess.run([SDK / "platform-tools/adb", "exec-out", "screencap", "-p"], capture_output=True, check=False).stdout)
            assert not wide, f"{name}: off the screen: {wide[:4]}"
        finally:
            shell("wm size reset; wm density reset; settings put system font_scale 1.0")
            time.sleep(2)


@check
def two_thousand_random_touches_do_not_crash_it() -> None:
    open_app(fresh=True)
    adb("logcat", "-c")
    out = adb("shell", f"monkey -p {APP} --pct-syskeys 0 --pct-anyevent 0 --pct-appswitch 0 --throttle 60 -s 7 2000", timeout=400)
    crash = re.findall(r"(FATAL EXCEPTION|ANR in) .*|// CRASH.*", adb("logcat", "-d") + out)
    assert not [c for c in crash if c], crash[:3]
    open_app()
    see("pieza a pieza")


def main() -> int:
    devices = re.findall(r"^(\S+)\tdevice$", adb("devices"), re.MULTILINE)
    if SERIAL in devices:
        devices = [SERIAL]
    if len(devices) != 1 or not devices[0].startswith("emulator-"):
        print(f"one running emulator, and nothing else, please (found: {devices or 'none'})")
        return 2
    adb("uninstall", APP)
    if "Success" not in adb("install", str(APK)):
        print(f"could not install {APK}")
        return 2
    only = sys.argv[2:]
    failed = 0
    for test in [t for t in CHECKS if not only or t.__name__ in only]:
        try:
            test()
            print(f"ok    {test.__name__}", flush=True)
        except Exception as problem:
            failed += 1
            print(f"FAIL  {test.__name__}: {problem}", flush=True)
            if SHOTS:
                (SHOTS / f"FAIL-{test.__name__}.png").write_bytes(subprocess.run([SDK / "platform-tools/adb", "exec-out", "screencap", "-p"], capture_output=True, check=False).stdout)
    print(f"{failed} failed")
    return bool(failed)


if __name__ == "__main__":
    sys.exit(main())
