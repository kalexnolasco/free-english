"""Draw the pictogram catalogue: `uv run python tools/pictograms/build.py` rewrites content/pictograms/.

One drawing system for every picture: a 120x120 sheet, a 3px ink line, the green fill marks what the word names,
yellow and orange mark light, sound or a question, and things keep their own colours. Colours come from the web's CSS variables with fallbacks, so a file also
reads on its own. Add a picture by adding a `picto(...)` call below; never edit the generated SVG by hand.
"""

from __future__ import annotations

import json
import math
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


def clock(hour: int, minute: int, shade: tuple[int, int] | None = None, cx: float = 60, cy: float = 62, r: float = 40) -> str:
    """A clock showing hour:minute. `shade` fills the minutes between two marks (0-60), as in "half past"."""

    def at(minutes: float, length: float) -> str:
        angle = math.radians(minutes * 6 - 90)
        return f"{n(cx + length * math.cos(angle))} {n(cy + length * math.sin(angle))}"

    out = [f'<circle class="pg-p" cx="{n(cx)}" cy="{n(cy)}" r="{n(r)}"/>']
    if shade:
        large = 1 if (shade[1] - shade[0]) * 6 > 180 else 0
        out.append(f'<path class="pg-s" d="M{n(cx)} {n(cy)}L{at(shade[0], r)}A{n(r)} {n(r)} 0 {large} 1 {at(shade[1], r)}Z"/>')
    out += [f'<path class="pg-n" stroke-width="2.5" d="M{at(mark, r - 7)}L{at(mark, r - 2)}"/>' for mark in range(0, 60, 5)]
    out.append(f'<path class="pg-n" stroke-width="4" d="M{n(cx)} {n(cy)}L{at(minute, r * 0.74)}"/>')
    out.append(f'<path class="pg-n" stroke="var(--accent,#0b7a3e)" stroke-width="5.5" d="M{n(cx)} {n(cy)}L{at((hour % 12 + minute / 60) * 5, r * 0.5)}"/>')
    out.append(f'<circle class="pg-k" cx="{n(cx)}" cy="{n(cy)}" r="3.5"/>')
    return "".join(out)


def sun(cx: float, cy: float, r: float) -> str:
    rays = "".join(f'<path class="pg-n" d="M{n(cx + (r + 4) * math.cos(a))} {n(cy + (r + 4) * math.sin(a))}L{n(cx + (r + 10) * math.cos(a))} {n(cy + (r + 10) * math.sin(a))}"/>' for a in (math.radians(k * 45) for k in range(8)))
    return f'<circle class="pg-s" cx="{n(cx)}" cy="{n(cy)}" r="{n(r)}"/>' + rays


def moon(cx: float, cy: float, r: float) -> str:
    return f'<path class="pg-s" d="M{n(cx + r * 0.3)} {n(cy - r)}a{n(r)} {n(r)} 0 1 0 {n(r * 0.7)} {n(r * 1.5)}a{n(r * 0.85)} {n(r * 0.85)} 0 0 1 {n(-r * 0.7)} {n(-r * 1.5)}Z"/>'


def bed(x0: float, w: float, lying: bool) -> str:
    out = [f'<path class="pg-n" d="M{n(x0)} 60V{n(BASE)}M{n(x0 + w)} 92V{n(BASE)}"/>', f'<rect class="pg-p" x="{n(x0)}" y="80" width="{n(w)}" height="12" rx="3"/>']
    out.append(f'<rect class="pg-p" x="{n(x0 + 4)}" y="71" width="{n(w * 0.26)}" height="9" rx="4"/>')
    if lying:
        out.append(f'<rect class="pg-a" x="{n(x0 + w * 0.34)}" y="66" width="{n(w * 0.63)}" height="14" rx="6"/>')
        out.append(f'<circle class="pg-p" cx="{n(x0 + w * 0.2)}" cy="66" r="8.5"/>')
    else:
        out.append(f'<rect class="pg-b" x="{n(x0 + w * 0.42)}" y="70" width="{n(w * 0.55)}" height="10" rx="4"/>')
    return "".join(out)


def plate(cx: float, cy: float, r: float, food: str) -> str:
    fork = f'<path class="pg-n" d="M{n(cx - r - 12)} {n(cy - 20)}V{n(cy + 22)}M{n(cx - r - 17)} {n(cy - 20)}v10q5 5 10 0v-10"/>'
    knife = f'<path class="pg-n" d="M{n(cx + r + 12)} {n(cy + 22)}V{n(cy - 20)}q7 8 0 20"/>'
    return fork + knife + f'<circle class="pg-p" cx="{n(cx)}" cy="{n(cy)}" r="{n(r)}"/><circle class="pg-n" cx="{n(cx)}" cy="{n(cy)}" r="{n(r * 0.66)}"/>' + food


def home(x0: float, w: float) -> str:
    top = BASE - w * 0.62
    return (
        f'<path class="pg-s" d="M{n(x0 + w * 0.1)} {n(top)}V{n(BASE)}H{n(x0 + w * 0.9)}V{n(top)}"/><path class="pg-r" d="M{n(x0)} {n(top + 3)}L{n(x0 + w / 2)} {n(top - w * 0.42)}L{n(x0 + w)} {n(top + 3)}Z"/>'
        f'<path class="pg-a" d="M{n(x0 + w * 0.4)} {n(BASE)}V{n(BASE - w * 0.34)}h{n(w * 0.2)}V{n(BASE)}"/>'
    )


def heart(cx: float, cy: float, s: float) -> str:
    return (
        f'<path class="pg-r" d="M{n(cx)} {n(cy + s)}C{n(cx - s * 1.7)} {n(cy - s * 0.1)} {n(cx - s * 0.8)} {n(cy - s * 1.3)} {n(cx)} {n(cy - s * 0.35)}C{n(cx + s * 0.8)} {n(cy - s * 1.3)} {n(cx + s * 1.7)} {n(cy - s * 0.1)} {n(cx)} {n(cy + s)}Z"/>'
    )


def go(x: float, y: float = 66) -> str:
    return f'<path class="pg-n" d="M{n(x)} {n(y)}h14M{n(x + 9)} {n(y - 5)}l5 5l-5 5"/>'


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
    sunrise = '<path class="pg-s" d="M32 84a28 28 0 0 1 56 0Z"/>' + "".join(f'<path class="pg-n" d="M{a}"/>' for a in ("60 44V32", "36 56l-8 -9", "84 56l8 -9", "24 76l-11 -3", "96 76l11 -3"))
    picto("good-morning", "good morning", "buenos días", sunrise + '<path class="pg-n" d="M8 84H112M24 96H96M40 106H80"/>', g)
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

    # Time
    ti = "La hora"
    picto("what-time", "What time is it?", "¿Qué hora es?", clock(3, 0, cx=66, cy=68, r=36) + bubble(2, 2, "?", 26), ti)
    picto("o-clock", "o'clock", "en punto", clock(3, 0), ti)
    picto("half-past", "half past", "y media", clock(3, 30, (0, 30)), ti)
    picto("quarter-past", "quarter past", "y cuarto", clock(3, 15, (0, 15)), ti)
    picto("quarter-to", "quarter to", "menos cuarto", clock(2, 45, (45, 60)), ti)
    horizon = '<path class="pg-n" d="M8 84H112M24 96H96M40 106H80"/>'
    picto("morning", "in the morning", "por la mañana", '<path class="pg-s" d="M32 84a28 28 0 0 1 56 0Z"/><path class="pg-n" d="M60 44V32M36 56l-8 -9M84 56l8 -9M24 76l-11 -3M96 76l11 -3"/>' + horizon, ti)
    picto("afternoon", "in the afternoon", "por la tarde", sun(60, 44, 20) + horizon, ti)
    stars = "".join(f'<circle class="pg-s" stroke-width="2" cx="{x}" cy="{y}" r="3.5"/>' for x, y in ((26, 30), (40, 58), (98, 70), (86, 20)))
    picto("night", "at night", "por la noche", moon(52, 48, 26) + stars + horizon, ti)

    # Daily routine
    r = "Rutina"
    picto("wake-up", "wake up", "despertarse", ground() + bed(14, 92, True) + sun(92, 30, 11) + waves(40, 46), r)
    picto("get-up", "get up", "levantarse", ground() + bed(6, 58, False) + person(92, 74), r)
    cup = '<path class="pg-b" d="M14 62h40v20a16 16 0 0 1 -16 16h-8a16 16 0 0 1 -16 -16Z"/><path class="pg-n" d="M54 68h5a7 7 0 0 1 0 14h-5"/>'
    toast = '<path class="pg-o" d="M70 60a9 9 0 0 1 8 -14h22a9 9 0 0 1 8 14v38H70Z"/>'
    picto("breakfast", "have breakfast", "desayunar", ground() + cup + toast + sun(28, 26, 9), r)
    office = '<path class="pg-b" d="M72 34h36v70H72Z"/>' + "".join(f'<rect class="pg-p" stroke-width="2" x="{x}" y="{y}" width="8" height="9"/>' for x in (79, 93) for y in (42, 58, 74))
    picto("go-to-work", "go to work", "ir a trabajar", ground() + person(24, 64) + go(44) + office, r)
    picto("lunch", "have lunch", "comer (al mediodía)", plate(60, 74, 26, '<circle class="pg-o" cx="54" cy="72" r="9"/><circle class="pg-a" cx="68" cy="78" r="7"/>') + sun(60, 20, 9), r)
    picto("go-home", "go home", "ir a casa", ground() + person(24, 64) + go(44) + home(66, 46), r)
    picto("dinner", "have dinner", "cenar", plate(60, 74, 26, '<circle class="pg-o" cx="54" cy="72" r="9"/><circle class="pg-a" cx="68" cy="78" r="7"/>') + moon(56, 20, 11), r)
    picto("go-to-bed", "go to bed", "acostarse", ground() + person(20, 62) + go(38) + bed(58, 54, False) + moon(88, 30, 12), r)
    week = "".join(f'<circle class="pg-a" stroke-width="2" cx="{26 + (i % 4) * 22.6}" cy="{62 + (i // 4) * 24}" r="7.5"/>' for i in range(7))
    picto("every-day", "every day", "todos los días", '<rect class="pg-p" x="12" y="22" width="96" height="86" rx="6"/><path class="pg-r" d="M12 44V28a6 6 0 0 1 6 -6h84a6 6 0 0 1 6 6v16Z"/>' + week, r)

    # Food and drink
    fd = "Comida y bebida"
    picto("water", "water", "agua", '<path class="pg-p" d="M34 20H86L78 106H42Z"/><path class="pg-b" d="M37 52H83L78 106H42Z"/>', fd)
    picto("bread", "bread", "pan", '<path class="pg-o" d="M16 102V66a24 24 0 0 1 24 -24h40a24 24 0 0 1 24 24v36Z"/><path class="pg-n" d="M44 56l8 13M62 56l8 13"/>', fd)
    picto("milk", "milk", "leche", '<path class="pg-p" d="M38 46L50 22H70L82 46V106H38Z"/><path class="pg-n" d="M38 46H82"/><rect class="pg-b" x="38" y="62" width="44" height="22"/>', fd)
    apple = '<path class="pg-r" d="M60 46c-10 -10 -36 -6 -36 22c0 24 16 40 27 40c4 0 6 -2 9 -2s5 2 9 2c11 0 27 -16 27 -40c0 -28 -26 -32 -36 -22Z"/>'
    picto("apple", "apple", "manzana", apple + '<path class="pg-n" d="M60 46q0 -12 6 -18"/><path class="pg-a" d="M67 27q14 -10 22 0q-12 10 -22 0Z"/>', fd)
    picto("chicken", "chicken", "pollo", '<path class="pg-p" d="M66 78l10 -10l20 20a7 7 0 1 1 -3 11a7 7 0 1 1 -11 -3Z"/><ellipse class="pg-o" cx="48" cy="50" rx="32" ry="26" transform="rotate(45 48 50)"/>', fd)
    grains = "".join(f'<path class="pg-n" stroke-width="2.5" d="M{x} {y}l5 -3"/>' for x, y in ((44, 50), (58, 44), (70, 52), (54, 56)))
    picto("rice", "rice", "arroz", '<path class="pg-p" d="M26 62a34 28 0 0 1 68 0Z"/>' + grains + '<path class="pg-b" d="M12 62H108a48 44 0 0 1 -96 0Z"/>', fd)
    picto("like", "I like", "me gusta", ground() + person(42, 76) + heart(90, 42, 17), fd)
    cross = '<path class="pg-n" stroke="var(--ink,currentColor)" stroke-width="5" d="M70 22l40 40M110 22l-40 40"/>'
    picto("dont-like", "I don't like", "no me gusta", ground() + person(42, 76) + heart(90, 42, 17) + cross, fd)

    # Questions
    qs = "Preguntas"
    picto("do-you", "Do you…?", "¿tú…? (pregunta)", ground() + me + arrow + person(86, 70) + bubble(2, 2, "do?", 44), qs)
    picto("yes", "Yes, I do.", "Sí.", '<circle class="pg-a" cx="60" cy="62" r="42"/><path class="pg-n" stroke="var(--surface,#fff)" stroke-width="9" d="M40 64l14 14l28 -32"/>', qs)
    picto("no", "No, I don't.", "No.", '<circle class="pg-r" cx="60" cy="62" r="42"/><path class="pg-n" stroke="var(--surface,#fff)" stroke-width="9" d="M44 46l32 32M76 46l-32 32"/>', qs)
    picto("what", "What…?", "¿qué…?", '<path class="pg-s" d="M34 62l26 -12l26 12v32l-26 12l-26 -12Z"/><path class="pg-n" d="M34 62l26 12l26 -12M60 74v32"/>' + bubble(58, 4, "?", 26, 1), qs)
    picto("where", "Where…?", "¿dónde…?", '<path class="pg-r" d="M60 110C40 82 28 68 28 50a32 32 0 0 1 64 0c0 18 -12 32 -32 60Z"/><circle class="pg-p" cx="60" cy="50" r="12"/>', qs)
    picto("when", "When…?", "¿cuándo…?", clock(10, 10, cx=66, cy=68, r=36) + bubble(2, 2, "?", 26), qs)
    picto("do-they", "Do they…?", "¿ellos…? (pregunta)", ground() + person(18, 56, hi=False) + go(32) + person(66, 62, "woman") + person(98, 66, "man") + bubble(2, 2, "do?", 44), qs)

    # Places in town
    ci = "Ciudad"
    columns = "".join(f'<rect class="pg-p" x="{x}" y="46" width="12" height="46"/>' for x in (22, 43, 65, 86))
    picto("bank", "bank", "banco", '<path class="pg-s" d="M12 42L60 14L108 42Z"/><text class="pg-t" x="60" y="38" font-size="16">€</text>' + columns + '<rect class="pg-a" x="12" y="92" width="96" height="12"/>', ci)
    cart_items = '<circle class="pg-r" cx="50" cy="32" r="9"/><rect class="pg-o" x="66" y="20" width="14" height="22" rx="3"/>'
    cart = '<path class="pg-a" d="M30 40H102L92 78H36Z"/><path class="pg-n" stroke-width="4" d="M8 26h14l14 52h56"/><circle class="pg-k" cx="44" cy="94" r="7"/><circle class="pg-k" cx="86" cy="94" r="7"/>'
    picto("supermarket", "supermarket", "supermercado", cart_items + cart, ci)
    cross = '<path class="pg-r" d="M53 38h14v11h11v14h-11v11h-14v-11h-11v-14h11Z"/>'
    picto("hospital", "hospital", "hospital", ground() + '<rect class="pg-p" x="18" y="28" width="84" height="76"/>' + cross + '<rect class="pg-b" x="50" y="82" width="20" height="22"/>', ci)
    school = (
        '<path class="pg-n" d="M60 28V8"/><path class="pg-a" d="M60 8h16l-4 5l4 5H60Z"/><path class="pg-o" d="M20 54V104H100V54"/><path class="pg-r" d="M12 58L60 28L108 58Z"/>'
        '<circle class="pg-p" cx="60" cy="46" r="7"/><rect class="pg-p" x="28" y="66" width="14" height="14"/><rect class="pg-p" x="78" y="66" width="14" height="14"/><rect class="pg-b" x="51" y="78" width="18" height="26"/>'
    )
    picto("school", "school", "colegio", ground() + school, ci)
    bench = '<path class="pg-n" stroke-width="4" d="M66 84H110M70 84V104M106 84V104M66 74H110"/>'
    picto("park", "park", "parque", ground() + '<path class="pg-o" d="M34 70h10v34H34Z"/><circle class="pg-a" cx="39" cy="48" r="26"/>' + bench, ci)
    train = '<rect class="pg-b" x="28" y="12" width="64" height="78" rx="14"/><rect class="pg-p" x="36" y="22" width="48" height="26" rx="4"/><circle class="pg-s" cx="42" cy="72" r="6"/><circle class="pg-s" cx="78" cy="72" r="6"/>'
    picto("station", "station", "estación", train + '<path class="pg-n" d="M40 90L28 112M80 90L92 112M33 104H87"/>', ci)
    cloche = '<path class="pg-a" d="M18 86h84l-6 12H24Z"/><path class="pg-p" d="M22 80a38 38 0 0 1 76 0Z"/><path class="pg-n" d="M14 80H106"/><circle class="pg-s" cx="60" cy="37" r="5"/>'
    picto("restaurant", "restaurant", "restaurante", cloche, ci)
    picto("pharmacy", "pharmacy", "farmacia", '<rect class="pg-p" x="20" y="22" width="80" height="80" rx="10"/><path class="pg-a" d="M50 34h20v18h18v20h-18v18h-20v-18h-18v-20h18Z"/>', ci)
    windows = "".join(f'<rect class="pg-p" stroke-width="2" x="{x}" y="{y}" width="7" height="8"/>' for x, y in ((20, 60), (29, 60), (20, 76), (29, 76), (52, 38), (64, 38), (52, 56), (64, 56), (52, 74), (64, 74), (86, 70), (95, 70)))
    picto("town", "town", "ciudad, pueblo", ground() + '<rect class="pg-b" x="14" y="50" width="26" height="54"/><rect class="pg-s" x="44" y="28" width="32" height="76"/><rect class="pg-r" x="80" y="60" width="26" height="44"/>' + windows, ci)

    # Directions
    di = "Direcciones"
    head = 'stroke="none" class="pg-a"'
    shaft = 'class="pg-n" stroke="var(--accent,#0b7a3e)" stroke-width="12" stroke-linecap="butt"'
    picto("excuse-me", "Excuse me", "perdone, disculpe", ground() + person(44, 76, arm="up-right") + bubble(72, 6, "?", 26), di)
    picto("turn-left", "turn left", "gira a la izquierda", f'<path {shaft} d="M78 112V62q0 -16 -16 -16H36"/><path {head} d="M40 24L12 46L40 68Z"/>', di)
    picto("turn-right", "turn right", "gira a la derecha", f'<path {shaft} d="M42 112V62q0 -16 16 -16H84"/><path {head} d="M80 24L108 46L80 68Z"/>', di)
    picto("straight-on", "go straight on", "sigue todo recto", f'<path {shaft} d="M60 112V40"/><path {head} d="M36 44L60 12L84 44Z"/>', di)
    picto("next-to", "next to", "al lado de", ground() + '<rect class="pg-p" x="14" y="50" width="42" height="54"/><rect class="pg-a" x="64" y="50" width="42" height="54"/>', di)
    road = '<path class="pg-k pg-lo" d="M0 66H120V88H0Z"/><path class="pg-n" stroke="var(--surface,#fff)" stroke-dasharray="8 8" d="M4 77H116"/>'
    picto("opposite", "opposite", "enfrente de", '<rect class="pg-p" x="30" y="14" width="60" height="44"/>' + road + '<rect class="pg-a" x="30" y="96" width="60" height="20"/>', di)
    picto("between", "between", "entre", ground() + '<rect class="pg-p" x="8" y="50" width="30" height="54"/><rect class="pg-a" x="45" y="50" width="30" height="54"/><rect class="pg-p" x="82" y="50" width="30" height="54"/>', di)
    folded = '<path class="pg-p" d="M14 30l30 -10l32 10l30 -10v78l-30 10l-32 -10l-30 10Z"/><path class="pg-n" d="M44 20v78M76 30v78"/>'
    route = '<path class="pg-n" stroke="var(--pg-orange,#f28c28)" stroke-dasharray="6 6" d="M24 88q20 -30 40 -10t30 -30"/>'
    picto("map", "map", "mapa", folded + route + '<path class="pg-r" d="M94 56c-6 -8 -10 -12 -10 -18a10 10 0 0 1 20 0c0 6 -4 10 -10 18Z"/>', di)

    # Can and can't
    po = "Poder"
    badge_yes = '<circle class="pg-a" cx="92" cy="36" r="16"/><path class="pg-n" stroke="var(--surface,#fff)" stroke-width="5" d="M84 36l6 6l11 -12"/>'
    badge_no = '<circle class="pg-r" cx="92" cy="36" r="16"/><path class="pg-n" stroke="var(--surface,#fff)" stroke-width="5" d="M86 30l12 12M98 30l-12 12"/>'
    picto("can", "can", "poder, saber", ground() + person(46, 78) + badge_yes, po)
    picto("cant", "can't", "no poder, no saber", ground() + person(46, 78) + badge_no, po)
    swim = '<circle class="pg-p" cx="50" cy="58" r="11"/><path class="pg-a" d="M39 56a11 11 0 0 1 22 0Z"/><path class="pg-b" d="M4 66q14 -8 28 0t28 0t28 0t28 0V112H4Z"/><path class="pg-n" stroke-width="4" d="M64 64q14 -26 30 -8"/>'
    picto("swim", "swim", "nadar", swim, po)
    car = (
        '<path class="pg-a" d="M10 84V70l14 -4l14 -18h40l16 18l16 4v14Z"/><path class="pg-p" d="M43 52h15v14H32Z"/><path class="pg-p" d="M64 52h12l12 14H64Z"/>'
        '<circle class="pg-k" cx="34" cy="86" r="11"/><circle class="pg-k" cx="88" cy="86" r="11"/><circle class="pg-p" cx="34" cy="86" r="4"/><circle class="pg-p" cx="88" cy="86" r="4"/><path class="pg-n pg-lo" d="M4 100H116"/>'
    )
    picto("drive", "drive", "conducir", car, po)
    steam = '<path class="pg-n" stroke="var(--pg-orange,#f28c28)" d="M44 34q-5 -6 0 -12t0 -12M60 32q-5 -6 0 -12t0 -12M76 34q-5 -6 0 -12t0 -12"/>'
    pot = '<path class="pg-r" d="M24 58h72v30a14 14 0 0 1 -14 14H38a14 14 0 0 1 -14 -14Z"/><path class="pg-n" d="M24 66h-8M96 66h8M28 58q32 -14 64 0"/><circle class="pg-k" cx="60" cy="48" r="3"/><path class="pg-n" d="M12 110H108"/>'
    picto("cook", "cook", "cocinar", steam + pot, po)
    picto("speak", "speak", "hablar", ground() + person(36, 76) + bubble(58, 8, "EN", 44), po)
    ball = '<circle class="pg-p" cx="60" cy="56" r="36"/><path class="pg-k" d="M60 42l13 9l-5 15h-16l-5 -15Z"/><path class="pg-n" d="M60 42V20M73 51l20 -7M68 66l12 16M52 66l-12 16M47 51l-20 -7"/>'
    picto("football", "football", "fútbol", '<path class="pg-a" d="M4 100h112v12H4Z"/>' + ball, po)
    picto(
        "window", "window", "ventana", '<rect class="pg-b" x="22" y="14" width="76" height="92" rx="4"/><rect class="pg-p" x="30" y="22" width="60" height="76"/>' + sun(44, 39, 5) + '<path class="pg-n" stroke-width="5" d="M60 22V98M30 60H90"/>', po
    )

    # Shopping
    co = "Compras"

    def tag(fill: str, text: str, size: int, light: bool = False) -> str:
        ink = ' style="fill:var(--surface,#fff)"' if light else ""
        return f'<path class="{fill}" d="M16 62L46 32H100a6 6 0 0 1 6 6v48a6 6 0 0 1 -6 6H46Z"/><circle class="pg-p" cx="38" cy="62" r="6"/><text class="pg-t"{ink} x="76" y="{62 + size // 3}" font-size="{size}">{text}</text>'

    awning = '<path class="pg-r" d="M10 26h100l-6 20H16Z"/><path class="pg-n" stroke="var(--surface,#fff)" stroke-width="5" d="M31 29l-2 14M50 29v14M70 29v14M89 29l2 14"/>'
    picto(
        "shop",
        "shop",
        "tienda",
        ground()
        + '<rect class="pg-p" x="16" y="46" width="88" height="58"/>'
        + awning
        + '<rect class="pg-b" x="24" y="60" width="20" height="22"/><rect class="pg-b" x="76" y="60" width="20" height="22"/><rect class="pg-a" x="50" y="70" width="20" height="34"/>',
        co,
    )
    picto("how-much", "How much is it?", "¿Cuánto cuesta?", tag("pg-s", "?", 34), co)
    picto(
        "money",
        "money",
        "dinero",
        '<rect class="pg-a" x="10" y="28" width="80" height="50" rx="4"/><circle class="pg-p" cx="50" cy="53" r="12"/><circle class="pg-s" cx="84" cy="82" r="22"/><text class="pg-t" x="84" y="90" font-size="22">€</text>',
        co,
    )
    picto(
        "buy",
        "buy",
        "comprar",
        '<rect class="pg-s" x="64" y="16" width="12" height="36" rx="6" transform="rotate(15 70 34)"/><circle class="pg-r" cx="46" cy="40" r="9"/><path class="pg-o" d="M24 46h72l6 60H18Z"/><path class="pg-n" d="M44 56V42a16 16 0 0 1 32 0V56"/>',
        co,
    )
    picto("expensive", "expensive", "caro", tag("pg-r", "€€€", 22, light=True), co)
    picto("cheap", "cheap", "barato", tag("pg-a", "€", 30, light=True), co)
    shirt = '<path class="pg-a" d="M40 20L14 34l10 22l12 -6V104h48V50l12 6l10 -22L80 20q-20 14 -40 0Z"/><text class="pg-t" style="fill:var(--surface,#fff)" x="60" y="86" font-size="30">M</text>'
    picto("size", "size", "talla", shirt, co)
    picto(
        "card", "card", "tarjeta", '<rect class="pg-b" x="12" y="30" width="96" height="62" rx="8"/><rect class="pg-s" x="24" y="48" width="20" height="16" rx="3"/><path class="pg-n" stroke="var(--surface,#fff)" d="M24 78h14M46 78h14M68 78h14"/>', co
    )

    (OUT / "index.json").write_text(json.dumps(CATALOGUE, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(CATALOGUE)} pictograms in {OUT}")


if __name__ == "__main__":
    build()
