"""Build a lesson video project from a lesson file, following the video standard.

    uv run python videos/lesson_video.py content/lessons/a1/greetings.md videos/a1-saludos

Copies the template (fonts, intro, outro), writes one scene per vocabulary item with its pictogram, the
recorded US audio of the term and the example, and the sentence breaking into coloured parts with the
Spanish gloss; adds a cover scene and, when the lesson body has one, a table scene. Spanish goes on screen
as captions; no paid call is made. Re-running overwrites the generated files, never guion.md.
"""

from __future__ import annotations

import html
import json
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "videos" / "plantilla"
AUDIO_PUBLIC = ROOT / "apps" / "web" / "public"
ACCENT = "us"
PART_STAGGER = 0.2
GLOSS_STAGGER = 0.15
HOLD = 1.8

FONTS = """    @font-face {
      font-family: "Bricolage Grotesque";
      src: url("assets/fonts/bricolage-grotesque-latin-wght-normal.woff2") format("woff2");
      font-weight: 200 800;
    }
    @font-face {
      font-family: "Martian Mono";
      src: url("assets/fonts/martian-mono-latin-wght-normal.woff2") format("woff2");
      font-weight: 100 800;
    }
    #root { position: absolute; inset: 0; display: flex; flex-direction: column; justify-content: center;
      padding: 0 160px; background: var(--bg); color: var(--ink); font-family: "Bricolage Grotesque", sans-serif; }
    .label { font-family: "Martian Mono", monospace; font-size: 30px; letter-spacing: 0.08em;
      text-transform: uppercase; color: var(--text-muted); }"""

WORD_CSS = """    .top { display: flex; align-items: center; gap: 72px; margin: 28px 0 64px; }
    .term { font-weight: 800; letter-spacing: -0.05em; line-height: 0.95; }
    .es { font-family: "Martian Mono", monospace; font-size: 40px; color: var(--accent); margin-top: 18px; }
    .picto { flex: none; width: 300px; height: 300px; color: var(--ink); background: var(--surface);
      border-radius: 40px; padding: 24px; }
    .sentence { display: flex; flex-wrap: wrap; gap: 22px; font-size: 76px; font-weight: 700; }
    .part { display: flex; flex-direction: column; align-items: flex-start; }
    .part span { padding: 6px 18px; border-radius: 16px; }
    .part small { font-family: "Martian Mono", monospace; font-size: 30px; font-weight: 500;
      color: var(--text-muted); margin: 14px 0 0 18px; }
    .c0 span { background: color-mix(in srgb, var(--accent) 18%, transparent); }
    .c1 span { background: color-mix(in srgb, var(--pg-yellow) 40%, transparent); }
    .c2 span { background: color-mix(in srgb, var(--pg-blue) 20%, transparent); }
    .c3 span { background: color-mix(in srgb, var(--pg-coral) 22%, transparent); }
    .c4 span { background: color-mix(in srgb, var(--pg-violet) 20%, transparent); }
    .caption { position: absolute; left: 0; right: 0; bottom: 70px; text-align: center; font-size: 40px;
      font-weight: 600; }
    .caption span { background: var(--ink); color: var(--surface); padding: 10px 26px; border-radius: 14px; }"""


@dataclass(frozen=True)
class Scene:
    cid: str
    duration: float
    audio: tuple[tuple[str, float, float], ...] = ()  # (asset path, start inside the scene, length)


def esc(text: str) -> str:
    return html.escape(str(text), quote=True)


def duration_of(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        check=True,
        capture_output=True,
        text=True,
    )
    return float(out.stdout.strip())


def composition(cid: str, css: str, body: str, js: str) -> str:
    return f"""<template>
  <style>
{FONTS}
{css}
  </style>
  <div id="root" data-composition-id="{cid}" data-width="1920" data-height="1080">
{body}
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
{js}
    window.__timelines["{cid}"] = tl;
  </script>
</template>
"""


def fade_out(at: float) -> str:
    return f'    tl.fromTo("#root", {{ opacity: 1 }}, {{ opacity: 0, duration: 0.3 }}, {at:.2f});'


def cover_scene(meta: dict, number: int) -> tuple[str, Scene]:
    items = "\n".join(f"      <li>{esc(o)}</li>" for o in meta.get("objectives", []))
    css = """    .title { font-size: 180px; font-weight: 800; letter-spacing: -0.05em; line-height: 0.95; margin: 24px 0; }
    .summary { font-size: 48px; font-weight: 600; max-width: 1400px; }
    ul { margin-top: 48px; list-style: none; font-family: "Martian Mono", monospace; font-size: 32px; }
    li { margin: 14px 0; padding-left: 44px; position: relative; }
    li::before { content: ""; position: absolute; left: 0; top: 0.35em; width: 22px; height: 22px;
      border-radius: 6px; background: var(--accent); }"""
    body = f"""    <div class="label">Lección {number:02d} · {esc(meta["level"])}</div>
    <div class="title">{esc(meta["title"])}</div>
    <div class="summary">{esc(meta["summary"])}</div>
    <ul data-hold>
{items}
    </ul>"""
    js = """    tl.fromTo(".title", { opacity: 0, y: 40 }, { opacity: 1, y: 0, duration: 0.5, ease: "power3.out" }, 0.1);
    tl.fromTo(".summary", { opacity: 0 }, { opacity: 1, duration: 0.4 }, 0.5);
    tl.fromTo("li", { opacity: 0, x: -20 }, { opacity: 1, x: 0, duration: 0.35, stagger: 0.3 }, 1.0);"""
    duration = 5.5
    return composition("cover", css, body, js + "\n" + fade_out(duration - 0.35)), Scene("cover", duration)


def word_scene(
    index: int,
    total: int,
    item: dict,
    label: str,
    picto: str,
    term_audio: tuple[str, float] | None,
    example_audio: tuple[str, float] | None,
) -> tuple[str, Scene]:
    cid = f"word-{index + 1}"
    term = item["term"]
    size = 220 if len(term) <= 8 else 160 if len(term) <= 14 else 120
    parts = item["breakdown"]
    spans = "\n".join(f'      <div class="part c{i % 5}"><span>{esc(p["en"])}</span><small>{esc(p["es"])}</small></div>' for i, p in enumerate(parts))
    t_term = 0.4
    dt = term_audio[1] if term_audio else 1.0
    ps = t_term + dt + 0.5
    da = example_audio[1] if example_audio else 1.5
    gs = ps + len(parts) * PART_STAGGER + 0.2
    end = max(ps + da, gs + len(parts) * GLOSS_STAGGER + 0.4) + HOLD
    body = f"""    <div class="label">{esc(label)} · {index + 1}/{total}</div>
    <div class="top">
      <div><div class="term" style="font-size: {size}px">{esc(term)}</div>
        <div class="es">{esc(item["translations"]["es"])}</div></div>
      {picto}
    </div>
    <div class="sentence">
{spans}
    </div>
    <div class="caption"><span>{esc(item["example_translations"]["es"])}</span></div>"""
    js = f"""    tl.fromTo(".term", {{ opacity: 0, x: -40 }}, {{ opacity: 1, x: 0, duration: 0.4, ease: "power3.out" }}, 0.05);
    tl.fromTo(".picto", {{ opacity: 0, scale: 0.8 }}, {{ opacity: 1, scale: 1, duration: 0.5, ease: "back.out(1.6)" }}, 0.2);
    tl.fromTo(".es", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.4 }}, {t_term + dt:.2f});
    tl.fromTo(".part span", {{ opacity: 0, y: 30 }}, {{ opacity: 1, y: 0, duration: 0.35, stagger: {PART_STAGGER} }}, {ps:.2f});
    tl.fromTo(".part small", {{ opacity: 0, y: -10 }}, {{ opacity: 1, y: 0, duration: 0.3, stagger: {GLOSS_STAGGER} }}, {gs:.2f});
    tl.fromTo(".caption", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.3 }}, {gs:.2f});
{fade_out(end - 0.35)}"""
    audio = []
    if term_audio:
        audio.append((term_audio[0], t_term, term_audio[1]))
    if example_audio:
        audio.append((example_audio[0], ps, example_audio[1]))
    return composition(cid, WORD_CSS, body, js), Scene(cid, round(end, 2), tuple(audio))


def table_scene(body_md: str) -> tuple[str, Scene] | None:
    rows = [r for r in body_md.splitlines() if r.startswith("|")]
    if len(rows) < 3:
        return None
    cells = [[c.strip() for c in r.strip("|").split("|")] for r in rows]
    head, data = cells[0], [c for c in cells[2:] if len(c) == 2]
    note = next((line[1:].strip() for line in body_md.splitlines() if line.startswith(">")), "")
    note = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", esc(note))
    trs = "\n".join(f'      <div class="row"><span class="es">{esc(a)}</span><span class="en">{esc(b)}</span></div>' for a, b in data)
    css = """    .rows { margin-top: 40px; }
    .row { display: flex; justify-content: space-between; align-items: baseline; gap: 40px; padding: 26px 0;
      border-bottom: 3px solid color-mix(in srgb, var(--ink) 12%, transparent); }
    .row .es { font-family: "Martian Mono", monospace; font-size: 32px; color: var(--text-muted); }
    .row .en { font-size: 84px; font-weight: 800; letter-spacing: -0.03em; color: var(--accent); }
    .note { margin-top: 48px; font-size: 40px; font-weight: 600; }
    .note b { background: color-mix(in srgb, var(--pg-yellow) 45%, transparent); padding: 2px 12px; border-radius: 10px; }"""
    body = f"""    <div class="label">{esc(head[0])} → {esc(head[1])}</div>
    <div class="rows">
{trs}
    </div>
    <div class="note" data-hold>{note}</div>"""
    js = """    tl.fromTo(".row", { opacity: 0, y: 24 }, { opacity: 1, y: 0, duration: 0.4, stagger: 0.5 }, 0.2);
    tl.fromTo(".note", { opacity: 0 }, { opacity: 1, duration: 0.4 }, 2.0);"""
    duration = 7.0
    return composition("table", css, body, js + "\n" + fade_out(duration - 0.35)), Scene("table", duration)


def main(lesson_file: str, out_dir: str) -> None:
    text = Path(lesson_file).read_text(encoding="utf-8")
    _, front, body_md = text.split("---", 2)
    meta = yaml.safe_load(front)
    out = Path(out_dir)
    for sub in ("assets/fonts", "compositions"):
        (out / sub).mkdir(parents=True, exist_ok=True)
    (out / "assets" / "audio").mkdir(exist_ok=True)
    for f in (TEMPLATE / "assets" / "fonts").iterdir():
        shutil.copy2(f, out / "assets" / "fonts" / f.name)
    for name in ("intro.html", "outro.html"):
        shutil.copy2(TEMPLATE / "compositions" / name, out / "compositions" / name)
    for name in ("hyperframes.json", "package.json", "AGENTS.md", "CLAUDE.md"):
        shutil.copy2(TEMPLATE / name, out / name)
    (out / "meta.json").write_text(json.dumps({"id": out.name, "name": out.name}, indent=2) + "\n")

    clips = json.loads((ROOT / "content" / "audio.json").read_text())["clips"][ACCENT]

    def audio_for(phrase: str) -> tuple[str, float] | None:
        key = clips.get(phrase)
        if not key:
            return None
        src = AUDIO_PUBLIC / key
        dest = out / "assets" / "audio" / src.name
        shutil.copy2(src, dest)
        return f"assets/audio/{src.name}", duration_of(dest)

    number = int(meta["order"])
    label = f"Lección {number:02d} · {meta['title']}"
    scenes = [Scene("intro", 3.0)]
    html_cover, cover = cover_scene(meta, number)
    (out / "compositions" / "cover.html").write_text(html_cover)
    scenes.append(cover)
    vocab = meta["vocabulary"]
    for i, item in enumerate(vocab):
        svg = (ROOT / "content" / "pictograms" / f"{item['image']}.svg").read_text().replace("<svg ", '<svg class="picto" ', 1)
        page, scene = word_scene(i, len(vocab), item, label, svg, audio_for(item["term"]), audio_for(item["example"]))
        (out / "compositions" / f"{scene.cid}.html").write_text(page)
        scenes.append(scene)
    table = table_scene(body_md)
    if table:
        (out / "compositions" / "table.html").write_text(table[0])
        scenes.append(table[1])
    scenes.append(Scene("outro", 3.0))

    mounts, sounds, t = [], [], 0.0
    for s in scenes:
        mounts.append(
            f'      <div id="{s.cid}" data-composition-id="{s.cid}" data-composition-src="compositions/{s.cid}.html"\n        data-start="{t:.2f}" data-duration="{s.duration:.2f}" data-track-index="0" data-width="1920" data-height="1080"></div>'
        )
        for k, (src, at, length) in enumerate(s.audio):
            sounds.append(f'      <audio id="a-{s.cid}-{k}" class="clip" src="{src}" data-start="{t + at:.2f}" data-duration="{length - 0.06:.2f}" data-track-index="1" data-volume="1"></audio>')
        t += s.duration
    page = (TEMPLATE / "index.html").read_text()
    start, stop = page.index('    <div id="main"'), page.index("    <script>\n      window.__timelines")
    root = f'    <div id="main" data-composition-id="main" data-start="0" data-duration="{t:.2f}" data-width="1920" data-height="1080">\n' + "\n".join(mounts + sounds) + "\n    </div>\n"
    (out / "index.html").write_text(page[:start] + root + page[stop:])
    print(f"{out}: {len(scenes)} scenes, {t:.1f} s, {len(sounds)} audio clips")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
