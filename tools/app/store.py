"""Draw the Google Play icon and feature graphic from the app's mark, in the brand's colours and type.

    uv run python tools/app/store.py

Needs Inkscape and Google Chrome. Writes into apps/android/store/es-ES/images; the PNGs are committed. The phone
screenshots next to them are taken on the emulator (apps/android/store/GUIA.md).
"""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

from icons import INK, MARK, ROOT, SHEET, render

STORE = ROOT / "apps/android/store/es-ES"
FONTS = ROOT / "apps/web/public/presentaciones/fonts.css"
# Full square: Google Play rounds the corners itself.
ICON = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" fill="{INK}"/><g transform="translate(3.2 3.2) scale(0.9)">{MARK}</g></svg>'
FEATURE = f"""<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="{FONTS.as_uri()}">
<style>*{{margin:0;box-sizing:border-box}}body{{width:1024px;height:500px;background:{INK};color:{SHEET};display:flex;align-items:center;gap:72px;padding:0 88px;font-family:"Bricolage Grotesque"}}
svg{{flex:none;width:216px}}p{{font-size:72px;white-space:nowrap;font-weight:700;letter-spacing:-.04em;line-height:1}}b{{color:#2fbf6b;font-weight:700}}</style>
<svg viewBox="12 14 44 36" fill="none">{MARK}</svg><p>Inglés desde cero,<br><b>pieza a pieza.</b></p>"""


def main() -> None:
    render(ICON, STORE / "images/icon.png", 512)
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "feature.html"
        page.write_text(FEATURE, encoding="utf-8")
        chrome = ["google-chrome", "--headless", f"--user-data-dir={tmp}/profile", "--hide-scrollbars", "--allow-file-access-from-files", "--window-size=1024,500"]
        subprocess.run([*chrome, "--virtual-time-budget=3000", f"--screenshot={STORE / 'images/featureGraphic.png'}", page.as_uri()], check=True, capture_output=True, timeout=60)
    print("store icon and feature graphic drawn")


if __name__ == "__main__":
    main()
