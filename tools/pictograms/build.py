"""Draw the pictogram catalogue: `uv run python tools/pictograms/build.py` rewrites content/pictograms/.

One drawing system for every picture: a 120x120 sheet, a 3px ink line, the green fill marks what the word names,
yellow and orange mark light, sound or a question, and things keep their own colours. Colours come from the web's CSS variables with fallbacks, so a file also
reads on its own. Add a picture by adding a `picto(...)` call below; never edit the generated SVG by hand.
"""

from __future__ import annotations

import json
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "content" / "pictograms"
BASE = 104.0
STYLE = (
    ".pg-a{fill:var(--accent,#0b7a3e)}.pg-s{fill:var(--pg-yellow,#f7c948)}.pg-r{fill:var(--pg-coral,#ef6a4c)}.pg-b{fill:var(--pg-blue,#3a78f2)}.pg-v{fill:var(--pg-violet,#8a63d2)}.pg-o{fill:var(--pg-orange,#f28c28)}.pg-p{fill:var(--surface,#fff)}"
    ".pg-k{fill:currentColor;stroke:none}.pg-lo{opacity:.42}.pg-n{fill:none}"
    ".pg-t{fill:currentColor;stroke:none;font-weight:700;font-family:inherit;text-anchor:middle}"
    ".pg-ta{fill:var(--accent,#0b7a3e);stroke:none;font-weight:700;font-family:inherit;text-anchor:middle}"
)
CATALOGUE: dict[str, dict[str, str]] = {}


def n(value: float) -> str:
    return f"{value:.1f}".rstrip("0").rstrip(".")


def person(cx: float, h: float, kind: str = "person", hi: bool = True, arm: str | None = None, base: float = BASE) -> str:
    """A figure standing on `base`. kind: person, man, woman, boy, girl. arm: up-left, up-right, out-left, out-right."""
    r = h * 0.16
    hy = base - h + r
    neck = hy + r + h * 0.035
    parts: list[str] = []
    if kind == "woman":
        parts.append(f'<rect class="pg-k" x="{n(cx - r - 3.5)}" y="{n(hy - r - 2)}" width="{n(2 * r + 7)}" height="{n(2 * r + h * 0.17)}" rx="{n(r + 2)}"/>')
    if kind == "girl":
        for side in (-1, 1):
            parts.append(f'<circle class="pg-k" cx="{n(cx + side * (r + 3))}" cy="{n(hy + 1)}" r="{n(r * 0.52)}"/>')
    fill = "pg-a" if hi else "pg-p"
    if kind in ("woman", "girl"):
        top, bottom = h * 0.22, h * 0.56
        parts.append(f'<path class="{fill}" d="M{n(cx - top / 2)} {n(neck)}H{n(cx + top / 2)}L{n(cx + bottom / 2)} {n(base)}H{n(cx - bottom / 2)}Z"/>')
        shoulder = top / 2
    else:
        width = h * 0.4
        parts.append(f'<rect class="{fill}" x="{n(cx - width / 2)}" y="{n(neck)}" width="{n(width)}" height="{n(base - neck)}" rx="{n(h * 0.1)}"/>')
        shoulder = width / 2
    if arm:
        vertical, side = arm.split("-")
        sign = -1 if side == "left" else 1
        x0, y0 = cx + sign * shoulder * 0.9, neck + h * 0.09
        x1, y1 = (cx + sign * h * 0.4, neck - h * 0.2) if vertical == "up" else (cx + sign * h * 0.45, neck + h * 0.13)
        parts.append(f'<path class="pg-n" stroke-width="4" d="M{n(x0)} {n(y0)}L{n(x1)} {n(y1)}"/>')
    parts.append(f'<circle class="pg-p" cx="{n(cx)}" cy="{n(hy)}" r="{n(r)}"/>')
    if kind in ("man", "boy", "girl"):
        parts.append(f'<path class="pg-k" d="M{n(cx - r - 1.5)} {n(hy - 1)}A{n(r + 1.5)} {n(r + 1.5)} 0 0 1 {n(cx + r + 1.5)} {n(hy - 1)}Z"/>')
    group = "".join(parts)
    return group if hi else f'<g class="pg-lo">{group}</g>'


def waves(x: float, y: float, side: int = 1) -> str:
    """Two short arcs: something moves or sounds here."""
    return "".join(f'<path class="pg-n" stroke="var(--pg-orange,#f28c28)" d="M{n(x + side * d)} {n(y - 5 - d * 0.4)}q{n(side * 4)} 5 0 {n(10 + d * 0.8)}"/>' for d in (0, 7))


def bubble(x: float, y: float, text: str, w: float = 30, tail: int = -1) -> str:
    """A speech bubble whose top-left corner is (x, y); the tail points down-left (-1) or down-right (1)."""
    tx = x + (8 if tail < 0 else w - 8)
    return (
        f'<path class="pg-s" d="M{n(x + 6)} {n(y)}h{n(w - 12)}a6 6 0 0 1 6 6v12a6 6 0 0 1 -6 6H{n(tx + 7)}l{n(tail * 8)} 8v-8H{n(x + 6)}a6 6 0 0 1 -6 -6v-12a6 6 0 0 1 6 -6Z"/>'
        f'<text class="pg-t" style="fill:var(--signal-ink,#0b0f0c)" x="{n(x + w / 2)}" y="{n(y + 18)}" font-size="17">{text}</text>'
    )


def ground() -> str:
    return f'<path class="pg-n pg-lo" d="M8 {n(BASE + 6)}H112"/>'


def picto(slug: str, en: str, es: str, body: str, group: str) -> None:
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" role="img"><title>{en}</title><style>{STYLE}</style>{body}</svg>\n'
    (OUT / f"{slug}.svg").write_text(svg, encoding="utf-8")
    CATALOGUE[slug] = {"en": en, "es": es, "group": group}


def number(value: int, word: str, es: str) -> None:
    dots = []
    columns = 5 if value <= 10 else 10
    size = 20 if columns == 5 else 10.4
    radius = 6.5 if columns == 5 else 3.6
    left = 60 - (columns - 1) * size / 2
    for i in range(value):
        dots.append(f'<circle class="pg-a" stroke-width="{2 if columns == 5 else 1.5}" cx="{n(left + (i % columns) * size)}" cy="{n(76 + (i // columns) * (size if columns == 5 else 14))}" r="{n(radius)}"/>')
    picto(f"number-{value}", word, es, f'<text class="pg-t" x="60" y="56" font-size="52">{value}</text>' + "".join(dots), "Números")


def build() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.svg"):
        old.unlink()

    # Greetings
    g = "Saludos"
    picto("hello", "hello", "hola", ground() + person(60, 78, arm="up-right") + waves(100, 34), g)
    picto("hi", "hi", "hola (informal)", ground() + person(38, 70, arm="up-right") + person(84, 70, arm="up-left") + bubble(45, 4, "hi!", 32), g)
    sun = '<path class="pg-s" d="M32 84a28 28 0 0 1 56 0Z"/>' + "".join(f'<path class="pg-n" d="M{a}"/>' for a in ("60 44V32", "36 56l-8 -9", "84 56l8 -9", "24 76l-11 -3", "96 76l11 -3"))
    picto("good-morning", "good morning", "buenos días", sun + '<path class="pg-n" d="M8 84H112M24 96H96M40 106H80"/>', g)
    door = '<path class="pg-o" d="M78 26h28v84H78Z"/><circle class="pg-k" cx="84" cy="70" r="2.5"/>'
    picto("goodbye", "goodbye", "adiós", ground() + door + person(46, 72, arm="up-left") + waves(16, 38, -1), g)
    picto("nice-to-meet-you", "Nice to meet you.", "Encantado de conocerte.", ground() + person(30, 74, "man", arm="out-right") + person(90, 74, "woman", arm="out-left") + '<circle class="pg-r" cx="60" cy="62" r="7"/>', g)
    picto("how-are-you", "How are you?", "¿Cómo estás?", ground() + person(32, 70, hi=False) + person(84, 70) + bubble(22, 2, "?", 26) + '<path class="pg-n" d="M79 49q5 4 10 0"/>', g)

    # Numbers
    words = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()
    spanish = "cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciséis diecisiete dieciocho diecinueve veinte".split()
    for value, (word, es) in enumerate(zip(words, spanish, strict=True)):
        number(value, word, es)
    candles = "".join(f'<path class="pg-n" d="M{x} 70V54"/><path class="pg-s" d="M{x} 50q-5 -7 0 -14q5 7 0 14Z"/>' for x in (40, 60, 80))
    cake = '<path class="pg-r" d="M22 70h76v36H22Z"/><path class="pg-n" stroke="var(--surface,#fff)" d="M22 84q9.5 8 19 0t19 0t19 0t19 0"/>' + candles
    picto("how-old-are-you", "How old are you?", "¿Cuántos años tienes?", cake + bubble(70, 4, "?", 26, 1), "Números")

    # People and the verb to be
    p = "Personas"
    me = person(26, 66, hi=False)
    arrow = '<path class="pg-n" d="M44 62H62M56 56l6 6l-6 6"/>'
    picto("i", "I am", "yo soy / yo estoy", ground() + person(60, 80) + '<path class="pg-n" stroke="var(--pg-orange,#f28c28)" stroke-width="4" d="M60 6v10M54 11l6 6l6 -6"/>', p)
    picto("you", "you are", "tú eres / tú estás", ground() + me + arrow + person(86, 70), p)
    picto("he", "he is", "él es / él está", ground() + me + arrow + person(86, 72, "man"), p)
    picto("she", "she is", "ella es / ella está", ground() + me + arrow + person(86, 72, "woman"), p)
    box = '<path class="pg-a" d="M66 62l22 -10l22 10v28l-22 10l-22 -10Z"/><path class="pg-n" d="M66 62l22 10l22 -10M88 72v28"/>'
    picto("it", "it is", "es / está (una cosa)", ground() + me + arrow + box, p)
    picto("we", "we are", "nosotros somos / estamos", ground() + person(24, 58, "woman") + person(60, 70) + person(96, 58, "man") + '<path class="pg-n" stroke="var(--pg-orange,#f28c28)" stroke-width="4" d="M14 20v-8H106v8"/>', p)
    picto("they", "they are", "ellos son / están", ground() + person(18, 56, hi=False) + '<path class="pg-n" d="M32 66H44M39 61l5 5l-5 5"/>' + person(66, 62, "woman") + person(98, 66, "man"), p)
    picto("not", "I'm not", "no soy / no estoy", ground() + person(52, 78) + '<circle class="pg-p" cx="92" cy="34" r="16"/><path class="pg-n" stroke="var(--danger,#b62c18)" stroke-width="4.5" d="M85 27l14 14M99 27l-14 14"/>', p)
    picto("are-you", "Are you…?", "¿eres…? / ¿estás…?", ground() + me + arrow + person(86, 70) + bubble(4, 2, "?", 26), p)

    # Family: the green figure is the one the word names.
    f = "Familia"
    picto("mother", "mother", "madre", ground() + person(46, 82, "woman") + person(88, 50, "boy", hi=False), f)
    picto("father", "father", "padre", ground() + person(46, 82, "man") + person(88, 50, "girl", hi=False), f)
    picto("brother", "brother", "hermano", ground() + person(40, 60, "girl", hi=False) + person(80, 64, "boy"), f)
    picto("sister", "sister", "hermana", ground() + person(40, 64, "boy", hi=False) + person(80, 60, "girl"), f)
    picto("son", "son", "hijo", ground() + person(40, 82, "woman", hi=False) + person(84, 52, "boy"), f)
    picto("daughter", "daughter", "hija", ground() + person(40, 82, "man", hi=False) + person(84, 52, "girl"), f)
    ring = '<circle class="pg-n" stroke="var(--pg-orange,#f28c28)" stroke-width="4" cx="60" cy="18" r="8"/>'
    picto("husband", "husband", "marido", ground() + ring + person(36, 78, "woman", hi=False) + person(84, 82, "man"), f)
    picto("wife", "wife", "mujer, esposa", ground() + ring + person(36, 82, "man", hi=False) + person(84, 78, "woman"), f)
    picto("parents", "parents", "padres (padre y madre)", ground() + person(30, 82, "man") + person(90, 78, "woman") + person(60, 44, "boy", hi=False), f)
    picto("family", "family", "familia", ground() + person(18, 66, "man") + person(48, 62, "woman") + person(78, 44, "girl") + person(104, 40, "boy"), f)

    # Things that appear in the examples
    t = "Cosas"
    picto("house", "house", "casa", '<path class="pg-s" d="M22 58v48h76V58"/><path class="pg-r" d="M12 62l48 -42l48 42Z"/><path class="pg-a" d="M50 106V78h20v28"/>', t)
    picto("clock", "clock", "reloj", '<circle class="pg-p" cx="60" cy="62" r="44"/><path class="pg-n" stroke="var(--accent,#0b7a3e)" stroke-width="5" d="M60 62V34M60 62l20 12"/><circle class="pg-k" cx="60" cy="62" r="3.5"/>', t)
    picto("coffee", "coffee", "café", '<path class="pg-b" d="M22 50h60v30a24 24 0 0 1 -24 24h-12a24 24 0 0 1 -24 -24Z"/><path class="pg-n" d="M82 58h8a10 10 0 0 1 0 20h-8"/>' + waves(44, 28), t)
    picto("egg", "egg", "huevo", '<path class="pg-p" d="M60 14c20 0 34 30 34 52a34 34 0 0 1 -68 0c0 -22 14 -52 34 -52Z"/><circle class="pg-s" cx="60" cy="72" r="15"/>', t)
    cat = '<path class="pg-o" d="M30 106V56l-4 -30l20 14h28l20 -14l-4 30v50Z"/><circle class="pg-k" cx="48" cy="62" r="3.5"/><circle class="pg-k" cx="72" cy="62" r="3.5"/><path class="pg-n" stroke="var(--surface,#fff)" d="M54 76q6 5 12 0"/>'
    picto("cat", "cat", "gato", cat, t)

    (OUT / "index.json").write_text(json.dumps(CATALOGUE, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(CATALOGUE)} pictograms in {OUT}")


if __name__ == "__main__":
    build()
