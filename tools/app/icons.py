"""Draw the Android app's launcher icons and splash screens from the web icon (apps/web/public/icon.svg).

    uv run python tools/app/icons.py

Needs Inkscape. Writes into apps/android/android/app/src/main/res: the legacy and round icons, the adaptive icon's
foreground (the mark alone, inside the 66% safe zone, on the ink background colour) and every splash.png at the size
Capacitor's template already has. Run it again when the mark changes; the PNGs are committed.
"""

from __future__ import annotations

import struct
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "apps/android/android/app/src/main/res"
INK, SHEET = "#0b0f0c", "#f3f4f1"
MARK = '<path d="M16 42h32M16 22h13M36 22h12M16 32h8M30 32h18" stroke="#f3f4f1" stroke-width="5" stroke-linecap="round"/><circle cx="48" cy="42" r="6" fill="#2fbf6b"/>'
DENSITIES = {"mdpi": 1, "hdpi": 1.5, "xhdpi": 2, "xxhdpi": 3, "xxxhdpi": 4}

ICON = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="12" fill="{INK}"/>{MARK}</svg>'
ROUND = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><circle cx="32" cy="32" r="32" fill="{INK}"/><g transform="translate(5.1 5.1) scale(0.84)">{MARK}</g></svg>'
# Adaptive foreground: a 108-unit canvas, the mark scaled into the central 66 units (what every launcher mask keeps).
FOREGROUND = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 108 108"><g transform="translate(25 25) scale(0.906)">{MARK}</g></svg>'


def render(svg: str, out: Path, width: int, height: int | None = None) -> None:
    with tempfile.NamedTemporaryFile("w", suffix=".svg", delete=False) as tmp:
        tmp.write(svg)
    subprocess.run(
        ["inkscape", tmp.name, "--export-type=png", f"--export-filename={out}", f"--export-width={width}", f"--export-height={height or width}"],
        check=True,
        capture_output=True,
    )
    Path(tmp.name).unlink()


def size(png: Path) -> tuple[int, int]:
    return struct.unpack(">II", png.read_bytes()[16:24])


def splash(width: int, height: int) -> str:
    side = min(width, height) * 0.28
    x, y = (width - side) / 2, (height - side) / 2
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}"><rect width="{width}" height="{height}" fill="{SHEET}"/>'
        f'<svg x="{x}" y="{y}" width="{side}" height="{side}" viewBox="0 0 64 64"><rect width="64" height="64" rx="12" fill="{INK}"/>{MARK}</svg></svg>'
    )


def main() -> None:
    for name, scale in DENSITIES.items():
        folder = RES / f"mipmap-{name}"
        render(ICON, folder / "ic_launcher.png", round(48 * scale))
        render(ROUND, folder / "ic_launcher_round.png", round(48 * scale))
        render(FOREGROUND, folder / "ic_launcher_foreground.png", round(108 * scale))
    for png in RES.glob("drawable*/splash.png"):
        width, height = size(png)
        render(splash(width, height), png, width, height)
    (RES / "values/ic_launcher_background.xml").write_text(f'<?xml version="1.0" encoding="utf-8"?>\n<resources>\n    <color name="ic_launcher_background">{INK.upper()}</color>\n</resources>\n')
    print("icons and splash screens drawn")


if __name__ == "__main__":
    main()
