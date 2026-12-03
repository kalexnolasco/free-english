"""Build one slide deck per lesson, with animated SVG pictograms, from content/.

    uv run python tools/slides/build.py [--out apps/web/public/presentaciones]

Every deck is a single self-contained HTML file (brand tokens and pictograms inline, fonts from Google Fonts
with a system fallback). Slides: cover, one per vocabulary item, one per section of the lesson body, one per
exercise, a summary, the references and the closing card. Audio plays the recorded clips from ../audio/ when
the deck is served by the web app, and falls back to the browser's voice elsewhere.
"""

from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
CONTENT = ROOT / "content"
OUT_DEFAULT = ROOT / "apps" / "web" / "public" / "presentaciones"
COLOURS = ("accent", "pg-yellow", "pg-blue", "pg-coral", "pg-violet")


def esc(text: object) -> str:
    return html.escape(str(text), quote=True)


def inline(text: str) -> str:
    out = esc(text)
    out = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", out)
    return re.sub(r"(?<![\w*])\*(?!\s)(.+?)\*(?!\w)", r"<i>\1</i>", out)


def load_lessons() -> list[dict]:
    """The illustrated lessons: a deck is built only when every word has its drawing (A2 to B2 have none yet)."""
    lessons = []
    for path in sorted((CONTENT / "lessons").glob("*/*.md")):
        _, front, body = path.read_text(encoding="utf-8").split("---", 2)
        meta = yaml.safe_load(front)
        meta["body"] = body
        if all(item.get("image") for item in meta.get("vocabulary", [])):
            lessons.append(meta)
    return sorted(lessons, key=lambda m: (m["level"], m["order"]))


def picto(name: str) -> str:
    svg = (CONTENT / "pictograms" / f"{name}.svg").read_text(encoding="utf-8")
    return svg.replace("<svg ", '<svg class="picto" aria-hidden="true" ', 1)


# ---- Markdown body -> sections -------------------------------------------------------------------------------


def blocks_to_html(lines: list[str]) -> str:
    """The little Markdown the lessons use: paragraphs, lists, dialogues, tables, quotes."""
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        if not line.strip():
            i += 1
            continue
        if line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            head, data = rows[0], [r for r in rows[2:]]
            ths = "".join(f"<th>{inline(h)}</th>" for h in head)
            trs = "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in data)
            out.append(f'<table class="grid anim-rows"><thead><tr>{ths}</tr></thead><tbody>{trs}</tbody></table>')
            continue
        if line.startswith(">"):
            quote = []
            while i < len(lines) and lines[i].startswith(">"):
                quote.append(lines[i][1:].strip())
                i += 1
            out.append(f'<aside class="note">{inline(" ".join(quote))}</aside>')
            continue
        if line.startswith("- "):
            items = []
            while i < len(lines) and lines[i].startswith("- "):
                items.append(lines[i][2:].strip())
                i += 1
            speaker = re.compile(r"^\*\*([^*]+):\*\*\s*(.*)$")
            if all(speaker.match(it) for it in items):
                names: list[str] = []
                bubbles = []
                for it in items:
                    who, said = speaker.match(it).groups()  # type: ignore[union-attr]
                    if who not in names:
                        names.append(who)
                    side = "left" if names.index(who) % 2 == 0 else "right"
                    bubbles.append(f'<div class="bubble {side}"><span class="who">{esc(who)}</span><button class="say" data-say="{esc(said)}">{inline(said)}</button></div>')
                out.append('<div class="dialogue anim-rows">' + "".join(bubbles) + "</div>")
            else:
                out.append('<ul class="anim-rows">' + "".join(f"<li>{inline(it)}</li>" for it in items) + "</ul>")
            continue
        para = []
        while i < len(lines) and lines[i].strip() and not lines[i].startswith(("|", ">", "- ", "#")):
            para.append(lines[i].strip())
            i += 1
        if para:
            out.append(f"<p>{inline(' '.join(para))}</p>")
        else:
            i += 1
    return "\n".join(out)


def sections(body: str) -> list[tuple[str, str]]:
    """(title, html) for the lesson intro and each ## section."""
    result: list[tuple[str, str]] = []
    title, current = "Cómo funciona", []
    for line in body.splitlines():
        if line.startswith("# "):
            continue
        if line.startswith("## "):
            if any(x.strip() for x in current):
                result.append((title, blocks_to_html(current)))
            title, current = line[3:].strip(), []
        else:
            current.append(line)
    if any(x.strip() for x in current):
        result.append((title, blocks_to_html(current)))
    return result


# ---- Slides -----------------------------------------------------------------------------------------------------


def slide(kind: str, inner: str, label: str = "") -> str:
    lab = f'<div class="label">{esc(label)}</div>' if label else ""
    return f'<section class="slide {kind}">{lab}{inner}</section>'


def cover(meta: dict) -> str:
    pictos = "".join(f'<div class="mini">{picto(v["image"])}</div>' for v in meta["vocabulary"][:6])
    objs = "".join(f"<li>{esc(o)}</li>" for o in meta.get("objectives", []))
    return slide(
        "cover",
        f"""<div class="cover-text"><div class="kicker">Lección {meta["order"]:02d} · {esc(meta["level"])}</div>
<h1>{esc(meta["title"])}</h1><p class="lead">{esc(meta["summary"])}</p>
<ul class="objectives anim-rows">{objs}</ul></div><div class="mosaic">{pictos}</div>""",
    )


def word(meta: dict, i: int, item: dict, clips: dict[str, str]) -> str:
    parts = "".join(f'<span class="part" style="--c: var(--{COLOURS[k % 5]})"><span class="en">{esc(p["en"])}</span><span class="gl">{esc(p["es"])}</span></span>' for k, p in enumerate(item["breakdown"]))
    term_clip, ex_clip = clips.get(item["term"], ""), clips.get(item["example"], "")
    n = len(meta["vocabulary"])
    return slide(
        "word",
        f"""<div class="word-top"><div><h2 class="term">{esc(item["term"])}</h2>
<div class="tr">{esc(item["translations"]["es"])}</div>
<button class="say big" data-say="{esc(item["term"])}" data-clip="{esc(term_clip)}" aria-label="Escuchar">▶ Escuchar</button></div>
<div class="art">{picto(item["image"])}</div></div>
<div class="sentence">{parts}</div>
<div class="sentence-tools"><button class="say" data-say="{esc(item["example"])}" data-clip="{esc(ex_clip)}">▶ {esc(item["example"])}</button>
<span class="es-full">{esc(item["example_translations"]["es"])}</span></div>""",
        f"Palabra {i + 1} de {n}",
    )


def body_slide(title: str, inner: str) -> str:
    return slide("text", f"<h2>{esc(title)}</h2><div class='prose'>{inner}</div>", "Gramática y uso")


def exercise(i: int, total: int, ex: dict) -> str:
    kinds = {"multiple_choice": "Elige", "fill_in": "Completa", "translate": "Traduce al inglés"}
    if ex["type"] == "multiple_choice":
        opts = "".join(f'<button class="opt" data-ok="{"1" if o == ex["answer"] else "0"}">{esc(o)}</button>' for o in ex["options"])
        body = f'<div class="options anim-rows">{opts}</div>'
    else:
        accepted = "|".join(ex.get("accept") or [ex["answer"]])
        body = f'<form class="free"><input aria-label="Tu respuesta" autocomplete="off" data-accept="{esc(accepted)}"><button>Comprobar</button></form><div class="verdict" aria-live="polite"></div>'
    return slide(
        "exercise",
        f"""<div class="kind">{kinds[ex["type"]]}</div><h2 class="prompt">{inline(ex["prompt"])}</h2>{body}
<button class="reveal">Ver la respuesta</button><div class="answer" hidden>{esc(ex["answer"])}</div>""",
        f"Ejercicio {i + 1} de {total}",
    )


def summary(meta: dict) -> str:
    cards = "".join(f'<div class="card"><div class="art-s">{picto(v["image"])}</div><b>{esc(v["term"])}</b><span>{esc(v["translations"]["es"])}</span></div>' for v in meta["vocabulary"])
    return slide("summary", f'<h2>Lo que ya sabes</h2><div class="cards anim-rows">{cards}</div>', "Repaso")


def references(meta: dict, refs: dict) -> str:
    mine = refs.get("lessons", {}).get(meta["id"], {})
    items = "".join(f"<li>{inline(x)}</li>" for x in mine.get("cefr", []) + mine.get("inventory", []))
    sources = "".join(f'<li><a href="{esc(s["url"])}" target="_blank" rel="noopener">{esc(s["title"])}</a> · {esc(s["publisher"])}, {esc(s["year"])}</li>' for s in refs.get("sources", []))
    if not items and not sources:
        return ""
    return slide(
        "refs",
        f"""<h2>De dónde sale esta lección</h2><ul class="anim-rows">{items}</ul>
<h3>Fuentes</h3><ul class="sources">{sources}</ul>""",
        "Referencias",
    )


def closing() -> str:
    return slide(
        "closing",
        '<h1>Compartir es <b>vivir.</b></h1><p class="lic">CC BY-SA 4.0</p><p class="foot">free english · un proyecto de kalexnolasco</p>',
    )


def deck(meta: dict, clips: dict[str, str], refs: dict, nav: tuple[str | None, str | None]) -> str:
    exs = meta.get("exercises", [])
    slides = [cover(meta)]
    slides += [word(meta, i, v, clips) for i, v in enumerate(meta["vocabulary"])]
    slides += [body_slide(t, h) for t, h in sections(meta["body"])]
    slides += [exercise(i, len(exs), e) for i, e in enumerate(exs)]
    slides += [summary(meta), references(meta, refs), closing()]
    prev_id, next_id = nav
    links = (f'<a href="{prev_id}.html">← Anterior</a>' if prev_id else "<span></span>") + (f'<a href="{next_id}.html">Siguiente →</a>' if next_id else "<span></span>")
    return PAGE.format(
        title=esc(f"{meta['order']:02d} · {meta['title']}"),
        css=CSS,
        slides="\n".join(s for s in slides if s),
        links=links,
        js=JS,
    )


def index(lessons: list[dict]) -> str:
    cards = "".join(
        f'<a class="lesson" href="{m["id"]}.html"><div class="art-s">{picto(m["vocabulary"][0]["image"])}</div><span class="kicker">Lección {m["order"]:02d}</span><b>{esc(m["title"])}</b><span>{esc(m["summary"])}</span></a>' for m in lessons
    )
    return INDEX.format(css=CSS, cards=cards)


def main(out: Path) -> None:
    lessons = load_lessons()
    clips = json.loads((CONTENT / "audio.json").read_text(encoding="utf-8"))["clips"].get("us", {})
    clips = {k: "../" + v for k, v in clips.items()}
    refs_file = CONTENT / "references.json"
    refs = json.loads(refs_file.read_text(encoding="utf-8")) if refs_file.exists() else {}
    out.mkdir(parents=True, exist_ok=True)
    ids = [m["id"] for m in lessons]
    for k, meta in enumerate(lessons):
        nav = (ids[k - 1] if k else None, ids[k + 1] if k + 1 < len(ids) else None)
        (out / f"{meta['id']}.html").write_text(deck(meta, clips, refs, nav), encoding="utf-8")
    (out / "index.html").write_text(index(lessons), encoding="utf-8")
    graph = json.loads((CONTENT / "course-graph.json").read_text(encoding="utf-8"))
    curriculum = json.loads((CONTENT / "curriculum.json").read_text(encoding="utf-8"))
    (out / "ruta.html").write_text(route(lessons, graph, curriculum), encoding="utf-8")
    print(f"{len(lessons)} decks in {out}")


# ---- Course route graph ------------------------------------------------------------------------------------------

KIND_COLOUR = {"funcion": "var(--pg-orange)", "gramatica": "var(--accent)", "vocabulario": "var(--pg-blue)"}


def route(lessons: list[dict], graph: dict, curriculum: list[dict]) -> str:
    """ruta.html: lessons along a winding path (3 months x 4), each with the concepts it teaches around it."""
    by_id = {m["id"]: m for m in lessons}
    es_title = {c["lesson"]: c["title_es"] for c in curriculum}
    month = {c["lesson"]: c["month_title"] for c in curriculum}
    order = [m["id"] for m in lessons]
    pos: dict[str, tuple[float, float]] = {}
    for k, lid in enumerate(order):
        row, col = divmod(k, 4)
        col = col if row % 2 == 0 else 3 - col
        pos[lid] = (220 + col * 390, 190 + row * 400)
    concepts = graph["concepts"]
    cpos: dict[str, tuple[float, float]] = {}
    for lid in order:
        taught = graph["lessons"][lid]["teaches"]
        x0, y0 = pos[lid]
        for j, cid in enumerate(taught):
            cpos[cid] = (x0, y0 + 126 + j * 40)

    def curve(a: tuple[float, float], b: tuple[float, float], bend: float = 0.18) -> str:
        (x1, y1), (x2, y2) = a, b
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        dx, dy = x2 - x1, y2 - y1
        return f"M{x1:.0f} {y1:.0f} Q{mx - dy * bend:.0f} {my + dx * bend:.0f} {x2:.0f} {y2:.0f}"

    edges, nodes = [], []
    for lid in order:
        info = graph["lessons"][lid]
        for req in info["requires"]:
            edges.append(f'<path class="e req" data-a="{req}" data-b="{lid}" d="{curve(pos[req], pos[lid], 0.08)}" marker-end="url(#arrow)"/>')
        for cid in info["teaches"]:
            edges.append(f'<path class="e teach" data-a="{lid}" data-b="{cid}" d="M{pos[lid][0]:.0f} {pos[lid][1]:.0f} L{cpos[cid][0]:.0f} {cpos[cid][1]:.0f}"/>')
        for cid in info["uses"]:
            edges.append(f'<path class="e use" data-a="{cid}" data-b="{lid}" d="{curve(cpos[cid], pos[lid], 0.12)}"/>')
    for cid, (x, y) in cpos.items():
        c = concepts[cid]
        w = 24 + 9.6 * len(c["label"])
        nodes.append(
            f'<g class="n concept" data-id="{cid}" tabindex="0" role="button" aria-label="{esc(c["label"])}" transform="translate({x:.0f} {y:.0f})">'
            f'<rect x="{-w / 2:.0f}" y="-17" width="{w:.0f}" height="34" rx="17" style="--k:{KIND_COLOUR[c["kind"]]}"/>'
            f'<text y="5">{esc(c["label"])}</text></g>'
        )
    for k, lid in enumerate(order):
        x, y = pos[lid]
        m = by_id[lid]
        art = picto(m["vocabulary"][0]["image"]).replace(' class="picto"', ' class="picto" width="120" height="120"')
        nodes.append(
            f'<g class="n lesson" data-id="{lid}" tabindex="0" role="button" aria-label="Lección {k + 1}: {esc(es_title.get(lid, m["title"]))}" transform="translate({x:.0f} {y:.0f})">'
            f'<circle r="62"/><g class="pic" transform="translate(-40 -46) scale(.6667)">{art}</g>'
            f'<text class="num" x="-58" y="-48">{k + 1:02d}</text><text class="t" y="86">{esc(es_title.get(lid, m["title"]))}</text></g>'
        )
    months = "".join(f'<text class="month" x="24" y="{190 + r * 400 - 150}">Mes {r + 1} · {esc(month.get(order[r * 4], ""))}</text>' for r in range(3))
    data = {
        "lessons": {
            lid: {
                "n": k + 1,
                "title": es_title.get(lid, by_id[lid]["title"]),
                "en": by_id[lid]["title"],
                "summary": by_id[lid]["summary"],
                "month": month.get(lid, ""),
                **graph["lessons"][lid],
            }
            for k, lid in enumerate(order)
        },
        "concepts": concepts,
        "kinds": graph["kinds"],
    }
    return ROUTE.format(css=CSS, months=months, edges="\n".join(edges), nodes="\n".join(nodes), data=json.dumps(data, ensure_ascii=False))


ROUTE = """<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>La ruta del curso · free english</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,400..800&family=Martian+Mono:wght@400..600&display=swap" rel="stylesheet">
<style>{css}
body{{padding:32px 16px 48px}}
header,.wrap{{max-width:1500px;margin:0 auto}}
h1{{font-size:clamp(36px,6vw,64px);font-weight:800;letter-spacing:-.04em}}
h1 b{{color:var(--accent)}}
header p{{font-size:18px;margin-top:8px;max-width:820px}}
.legend{{display:flex;flex-wrap:wrap;gap:10px 22px;margin-top:16px;font-family:var(--mono);font-size:13px;align-items:center}}
.legend i{{display:inline-block;width:26px;height:4px;border-radius:2px;margin-right:8px;vertical-align:middle}}
.legend .chip{{width:14px;height:14px;border-radius:7px}}
.legend button{{font-family:var(--mono);font-size:13px;padding:7px 12px;border-radius:999px;background:var(--surface);box-shadow:inset 0 0 0 1.5px var(--line)}}
.legend button[aria-pressed=true]{{background:var(--ink);color:var(--surface);box-shadow:none}}
.wrap{{display:grid;grid-template-columns:minmax(0,1fr) 340px;gap:20px;margin-top:20px;align-items:start}}
@media (max-width:900px){{.wrap{{grid-template-columns:1fr}}}}
.map{{background:var(--surface);border-radius:28px;padding:8px;overflow:hidden}}
svg.graph{{width:100%;height:auto;display:block}}
.month{{font-family:var(--mono);font-size:15px;letter-spacing:.08em;text-transform:uppercase;fill:var(--text-muted)}}
.e{{fill:none;transition:opacity .25s,stroke-width .25s}}
.e.req{{stroke:var(--accent);stroke-width:4;stroke-dasharray:1400;stroke-dashoffset:1400;animation:draw 1.6s ease-out forwards}}
.e.teach{{stroke:var(--line);stroke-width:2}}
.e.use{{stroke:var(--pg-violet);stroke-width:1.6;stroke-dasharray:5 6;opacity:.28}}
.only-route .e.teach,.only-route .e.use,.only-route .concept{{opacity:0;pointer-events:none}}
.n{{cursor:pointer;outline:none}}
.lesson circle{{fill:var(--bg);stroke:var(--ink);stroke-width:3;transition:stroke-width .2s}}
.lesson .num{{font-family:var(--mono);font-size:14px;fill:var(--text-muted)}}
.lesson .t{{font-size:19px;font-weight:700;text-anchor:middle;fill:var(--ink)}}
.concept rect{{fill:color-mix(in srgb,var(--k) 16%,var(--surface));stroke:var(--k);stroke-width:2}}
.concept text{{font-family:var(--mono);font-size:13px;text-anchor:middle;fill:var(--ink)}}
.n{{opacity:0;animation:appear .5s ease-out forwards;animation-delay:calc(var(--i,0) * 40ms)}}
.focus .n,.focus .e{{opacity:.12}}
.focus .n.hot{{opacity:1}}.focus .e.hot{{opacity:1;stroke-width:4}}
.focus .e.use.hot{{stroke-width:2.4}}
.n.sel circle{{stroke:var(--accent);stroke-width:6}}
.n:focus-visible circle,.n:focus-visible rect{{stroke-width:5}}
@keyframes appear{{from{{opacity:0}}to{{opacity:1}}}}
@keyframes draw{{to{{stroke-dashoffset:0}}}}
aside.panel{{background:var(--surface);border-radius:28px;padding:22px;position:sticky;top:16px}}
.panel h2{{font-size:32px;line-height:1.05}}
.panel .kicker{{font-size:13px}}
.panel p{{margin-top:10px;font-size:16px}}
.panel h3{{font-family:var(--mono);font-size:12px;text-transform:uppercase;letter-spacing:.08em;color:var(--text-muted);margin:16px 0 6px}}
.panel ul{{list-style:none;display:flex;flex-wrap:wrap;gap:6px}}
.panel li button{{font-size:14px;padding:6px 10px;border-radius:999px;background:var(--bg);text-align:left}}
.panel li button:hover{{box-shadow:inset 0 0 0 2px var(--accent)}}
.panel .go{{display:inline-block;margin-top:16px;padding:10px 16px;border-radius:999px;background:var(--ink);color:var(--surface);text-decoration:none;font-weight:700}}
@media (prefers-reduced-motion:reduce){{.e.req{{animation:none;stroke-dashoffset:0}}.n{{animation:none;opacity:1}}}}
</style></head><body>
<header><h1>La ruta de <b>free english</b></h1>
<p>Las 12 lecciones del nivel A1 y cómo se conectan. Toca una lección o una idea para ver qué necesitas antes, qué te prepara para después y dónde se vuelve a practicar.</p>
<div class="legend"><span><i style="background:var(--accent)"></i>Hazla antes</span><span><i style="background:var(--line)"></i>Se enseña aquí</span>
<span><i style="background:var(--pg-violet);opacity:.6"></i>Se vuelve a practicar</span>
<span><i class="chip" style="background:var(--pg-orange)"></i>Para qué sirve</span><span><i class="chip" style="background:var(--accent)"></i>Gramática</span><span><i class="chip" style="background:var(--pg-blue)"></i>Vocabulario</span>
<button id="mode" aria-pressed="false">Ver solo la ruta</button><a href="index.html">Presentaciones</a></div></header>
<div class="wrap"><div class="map"><svg class="graph" id="g" viewBox="0 0 1600 1250" role="img" aria-label="Grafo de la ruta del curso">
<defs><marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="var(--accent)"/></marker></defs>
{months}
<g id="edges">{edges}</g>
<g id="nodes">{nodes}</g></svg></div>
<aside class="panel" id="panel" aria-live="polite"></aside></div>
<script>
const D={data};
const svg=document.getElementById('g'),panel=document.getElementById('panel');
[...document.querySelectorAll('.n')].forEach((n,i)=>n.style.setProperty('--i',i));
const E=[...document.querySelectorAll('.e')];
const lessonsOf=c=>Object.entries(D.lessons);
function pill(id){{const l=D.lessons[id];const c=D.concepts[id];const label=l?(l.n.toString().padStart(2,'0')+' · '+l.title):c.label;
 return '<li><button data-go="'+id+'">'+label+'</button></li>'}}
function list(title,ids){{return ids.length?'<h3>'+title+'</h3><ul>'+ids.map(pill).join('')+'</ul>':''}}
function select(id){{svg.classList.add('focus');document.querySelectorAll('.n').forEach(n=>n.classList.remove('hot','sel'));E.forEach(e=>e.classList.remove('hot'));
 const near=new Set([id]);E.forEach(e=>{{if(e.dataset.a===id||e.dataset.b===id){{e.classList.add('hot');near.add(e.dataset.a);near.add(e.dataset.b)}}}});
 near.forEach(x=>document.querySelector('.n[data-id="'+x+'"]')?.classList.add('hot'));document.querySelector('.n[data-id="'+id+'"]').classList.add('sel');
 const l=D.lessons[id];
 if(l){{const after=Object.keys(D.lessons).filter(k=>D.lessons[k].requires.includes(id));
  panel.innerHTML='<div class="kicker">Lección '+String(l.n).padStart(2,'0')+' · '+l.month+'</div><h2>'+l.title+'</h2><p>'+l.summary+'</p>'
  +list('Haz antes',l.requires)+list('Aquí aprendes',l.teaches)+list('Repasas',l.uses)+list('Te prepara para',after)
  +'<a class="go" href="'+id+'.html">Abrir la presentación</a>';}}
 else{{const c=D.concepts[id];const where=Object.keys(D.lessons).filter(k=>D.lessons[k].teaches.includes(id));
  const again=Object.keys(D.lessons).filter(k=>D.lessons[k].uses.includes(id));
  panel.innerHTML='<div class="kicker">'+D.kinds[c.kind]+'</div><h2>'+c.label+'</h2>'+list('Se aprende en',where)+list('Se practica otra vez en',again);}}
 panel.querySelectorAll('[data-go]').forEach(b=>b.onclick=()=>select(b.dataset.go));}}
function clear(){{svg.classList.remove('focus');document.querySelectorAll('.hot,.sel').forEach(x=>x.classList.remove('hot','sel'));
 panel.innerHTML='<div class="kicker">Cómo leerlo</div><h2>Empieza por la 01</h2>'
 +'<p>La línea verde es el orden recomendado: cada flecha sale de una lección que conviene hacer antes. Las ideas de colores son lo que aprendes en cada una, y las líneas violetas, dónde se vuelve a practicar.</p>'
 +'<p>Hay atajos: después de «El verbo ser y estar» puedes ir directo a «Lugares de la ciudad».</p>';}}
document.querySelectorAll('.n').forEach(n=>{{n.addEventListener('click',e=>{{e.stopPropagation();select(n.dataset.id)}});
 n.addEventListener('keydown',e=>{{if(e.key==='Enter'||e.key===' '){{e.preventDefault();select(n.dataset.id)}}}})}});
svg.addEventListener('click',clear);
const mode=document.getElementById('mode');mode.onclick=()=>{{const on=svg.classList.toggle('only-route');mode.setAttribute('aria-pressed',on)}};
clear();
</script></body></html>
"""


CSS = """
:root{--bg:#f3f4f1;--surface:#fbfbf9;--ink:#0b0f0c;--text-muted:#4a524c;--line:#d9ddd6;--accent:#0b7a3e;
--signal:#f7c948;--pg-yellow:#f7c948;--pg-coral:#ef6a4c;--pg-blue:#3a78f2;--pg-violet:#8a63d2;--pg-orange:#f28c28;
--display:"Bricolage Grotesque",ui-sans-serif,system-ui,sans-serif;--mono:"Martian Mono",ui-monospace,monospace;color-scheme:light}
*{box-sizing:border-box;margin:0;padding:0}
html,body{height:100%;background:var(--bg);color:var(--ink);font-family:var(--display)}
button{font:inherit;color:inherit;cursor:pointer;border:0;background:none}
a{color:var(--accent)}
.label,.kicker,.kind{font-family:var(--mono);font-size:22px;letter-spacing:.08em;text-transform:uppercase;color:var(--text-muted)}
.picto{width:100%;height:100%;color:var(--ink);overflow:visible}
"""

PAGE = """<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} · free english</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,400..800&family=Martian+Mono:wght@400..600&display=swap" rel="stylesheet">
<style>{css}
body{{overflow:hidden}}
.viewport{{position:fixed;inset:0;display:grid;place-items:center}}
.stage{{position:relative;width:1600px;height:900px;transform-origin:center;flex:none}}
.slide{{position:absolute;inset:0;padding:112px 96px 72px;display:none;flex-direction:column;justify-content:safe center;background:var(--bg)}}
.slide.on{{display:flex}}
.slide>.label{{position:absolute;top:40px;left:96px}}
h1{{font-size:112px;font-weight:800;letter-spacing:-.045em;line-height:.95}}
h2{{font-size:72px;font-weight:800;letter-spacing:-.035em;line-height:1}}
h3{{font-size:30px;margin:28px 0 10px}}
.lead{{font-size:34px;font-weight:600;max-width:820px;margin-top:20px}}
.cover{{flex-direction:row;align-items:center;gap:56px}}
.cover-text{{flex:1}}
.objectives{{list-style:none;margin-top:36px;font-family:var(--mono);font-size:22px}}
.objectives li{{padding-left:36px;position:relative;margin:12px 0}}
.objectives li::before{{content:"";position:absolute;left:0;top:.3em;width:18px;height:18px;border-radius:5px;background:var(--accent)}}
.mosaic{{display:grid;grid-template-columns:repeat(3,150px);gap:18px}}
.mini,.art,.art-s{{background:var(--surface);border-radius:28px;padding:14px;box-shadow:0 1px 0 var(--line)}}
.mini{{width:150px;height:150px}}
.word-top{{display:flex;align-items:center;gap:64px}}
.term{{font-size:150px;letter-spacing:-.05em}}
.tr{{font-family:var(--mono);font-size:34px;color:var(--accent);margin:14px 0 24px}}
.art{{width:300px;height:300px;flex:none;padding:22px}}
.say{{font-family:var(--mono);font-size:22px;padding:10px 18px;border-radius:999px;background:var(--surface);box-shadow:inset 0 0 0 2px var(--line)}}
.say:hover,.say.playing{{background:var(--accent);color:var(--surface);box-shadow:none}}
.say.big{{font-size:24px}}
.sentence{{display:flex;flex-wrap:wrap;gap:16px;margin-top:56px}}
.part{{display:flex;flex-direction:column;opacity:0;transform:translateY(24px)}}
.on .part{{animation:rise .5s cubic-bezier(.2,.8,.2,1) forwards;animation-delay:calc(.9s + var(--i,0) * .18s)}}
.part .en{{font-size:60px;font-weight:700;padding:4px 16px;border-radius:14px;background:color-mix(in srgb,var(--c) 22%,transparent)}}
.part .gl{{font-family:var(--mono);font-size:22px;color:var(--text-muted);margin:10px 0 0 16px}}
.sentence-tools{{display:flex;gap:24px;align-items:center;margin-top:32px}}
.es-full{{font-size:28px;font-weight:600}}
.prose{{margin-top:28px;font-size:30px;line-height:1.4;max-width:1300px}}
.prose p{{margin:0 0 18px}}
.prose ul{{list-style:none}}
.prose li{{margin:8px 0;padding-left:30px;position:relative}}
.prose li::before{{content:"";position:absolute;left:0;top:.55em;width:12px;height:12px;border-radius:3px;background:var(--accent)}}
.prose b{{background:color-mix(in srgb,var(--pg-yellow) 45%,transparent);padding:0 8px;border-radius:8px}}
.note{{margin-top:20px;padding:20px 26px;border-radius:20px;background:var(--surface);border-left:10px solid var(--pg-yellow);font-size:.93em}}
.grid{{border-collapse:collapse;font-size:.87em;margin:8px 0 6px}}
.grid th{{font-family:var(--mono);font-size:18px;text-transform:uppercase;letter-spacing:.06em;color:var(--text-muted);text-align:left;padding:6px 28px 6px 0}}
.grid td{{padding:7px 28px 7px 0;border-top:2px solid var(--line)}}
.dialogue{{display:flex;flex-direction:column;gap:14px;max-width:1100px}}
.bubble{{display:flex;gap:14px;align-items:center}}
.bubble.right{{flex-direction:row-reverse}}
.bubble .who{{font-family:var(--mono);font-size:20px;color:var(--text-muted);min-width:60px}}
.bubble .say{{font-family:var(--display);font-size:30px;font-weight:600;padding:14px 24px;border-radius:24px;background:var(--surface)}}
.bubble.right .say{{background:color-mix(in srgb,var(--accent) 14%,var(--surface))}}
.exercise .prompt{{font-size:56px;margin:20px 0 36px;max-width:1300px}}
.options{{display:flex;gap:20px;flex-wrap:wrap}}
.opt{{font-size:36px;font-weight:700;padding:18px 32px;border-radius:20px;background:var(--surface);box-shadow:inset 0 0 0 3px var(--line)}}
.opt.ok{{background:var(--accent);color:var(--surface);box-shadow:none}}
.opt.ko{{background:color-mix(in srgb,var(--pg-coral) 30%,var(--surface));text-decoration:line-through}}
.free{{display:flex;gap:16px}}
.free input{{font:inherit;font-size:36px;padding:14px 22px;border-radius:18px;border:3px solid var(--line);background:var(--surface);width:640px}}
.free input:focus{{outline:none;border-color:var(--accent)}}
.free button{{font-size:28px;font-weight:700;padding:0 28px;border-radius:18px;background:var(--ink);color:var(--surface)}}
.verdict{{margin-top:18px;font-size:30px;font-weight:700;min-height:40px}}
.reveal{{margin-top:28px;align-self:flex-start;font-family:var(--mono);font-size:20px;color:var(--text-muted);text-decoration:underline}}
.answer{{margin-top:14px;font-size:40px;font-weight:800;color:var(--accent)}}
.cards{{display:grid;grid-template-columns:repeat(5,1fr);gap:18px;margin-top:28px}}
.card{{display:flex;flex-direction:column;gap:6px;font-size:24px}}
.card .art-s{{height:150px;padding:14px}}
.card span{{font-family:var(--mono);font-size:18px;color:var(--text-muted)}}
.refs ul{{font-size:24px;line-height:1.45;margin-top:18px;max-width:1350px}}
.refs li{{margin:8px 0}}
.refs .sources{{font-size:20px}}
.closing{{align-items:center;text-align:center}}
.closing h1 b{{color:var(--accent);font-weight:800}}
.lic{{margin-top:28px;font-family:var(--mono);font-size:24px;color:var(--text-muted)}}
.foot{{margin-top:10px;font-family:var(--mono);font-size:24px}}
.anim-rows>*{{opacity:0;transform:translateY(18px)}}
.on .anim-rows>*{{animation:rise .45s cubic-bezier(.2,.8,.2,1) forwards;animation-delay:calc(.25s + var(--i,0) * .09s)}}
@keyframes rise{{to{{opacity:1;transform:none}}}}
.on .picto .pop{{transform-box:fill-box;transform-origin:center;animation:pop .5s cubic-bezier(.3,1.5,.5,1) both;animation-delay:calc(.15s + var(--d,0) * .08s)}}
.on .picto .draw{{stroke-dasharray:100;stroke-dashoffset:100;animation:draw 1.1s ease-out forwards;animation-delay:calc(var(--d,0) * .08s)}}
.on .picto .draw.fillin{{animation:draw 1.1s ease-out forwards,fillin .7s ease-out both;animation-delay:calc(var(--d,0) * .08s),calc(.35s + var(--d,0) * .08s)}}
.on .picto text.fillin{{animation:fillin .7s ease-out both;animation-delay:calc(.35s + var(--d,0) * .08s)}}
.on .art .picto,.on .mini .picto{{animation:bob 3.2s ease-in-out 1.6s infinite}}
@keyframes draw{{to{{stroke-dashoffset:0}}}}
@keyframes pop{{from{{transform:scale(.4);opacity:0}}to{{transform:none;opacity:1}}}}
@keyframes fillin{{from{{fill-opacity:0;opacity:.2}}to{{fill-opacity:1;opacity:1}}}}
@keyframes bob{{0%,100%{{transform:translateY(0)}}50%{{transform:translateY(-6px)}}}}
@media (prefers-reduced-motion:reduce){{*,*::before{{animation-duration:.01s!important;animation-delay:0s!important;animation-iteration-count:1!important}}}}
.bar{{position:fixed;left:0;right:0;bottom:0;display:flex;align-items:center;justify-content:space-between;gap:16px;padding:10px 18px;
font-family:var(--mono);font-size:14px;background:color-mix(in srgb,var(--bg) 88%,transparent)}}
.bar .progress{{position:absolute;left:0;top:0;height:3px;background:var(--accent);transition:width .3s}}
.bar nav{{display:flex;gap:10px;align-items:center}}
.bar button{{font-family:var(--mono);font-size:14px;padding:8px 14px;border-radius:999px;background:var(--surface);box-shadow:inset 0 0 0 1.5px var(--line)}}
.bar a{{text-decoration:none}}
.rotate{{display:none;position:fixed;top:0;left:0;right:0;padding:10px 16px;font-family:var(--mono);font-size:13px;text-align:center;background:var(--ink);color:var(--surface)}}
@media (orientation:portrait) and (max-width:700px){{.rotate{{display:block}}}}
</style></head>
<body><div class="rotate">Gira el móvil para ver la presentación más grande</div><div class="viewport"><main class="stage" id="stage">
{slides}
</main></div>
<div class="bar"><div class="progress" id="progress"></div><nav><a href="index.html">free english</a><span id="count"></span></nav>
<nav><button id="prev" aria-label="Diapositiva anterior">←</button><button id="next" aria-label="Diapositiva siguiente">→</button></nav>
<nav>{links}</nav></div>
<script>{js}</script></body></html>
"""

JS = r"""
const slides=[...document.querySelectorAll('.slide')];let cur=0;
const stage=document.getElementById('stage');
function fit(){const s=Math.min(innerWidth/1600,(innerHeight-52)/900);stage.style.transform='scale('+s+')';}
addEventListener('resize',fit);fit();
document.querySelectorAll('.anim-rows').forEach(g=>[...g.children].forEach((c,i)=>c.style.setProperty('--i',i)));
document.querySelectorAll('.sentence').forEach(g=>[...g.children].forEach((c,i)=>c.style.setProperty('--i',i)));
// Pictograms draw themselves: every stroked shape gets pathLength=1, filled ones fade in after the line.
document.querySelectorAll('.picto').forEach(svg=>{[...svg.querySelectorAll('path,circle,rect,ellipse,line,polyline,polygon')].forEach((el,i)=>{
 el.style.setProperty('--d',i);
 if(['path','line','polyline'].includes(el.tagName)){el.setAttribute('pathLength','100');el.classList.add('draw');}
 else el.classList.add('pop');
 if(el.classList.contains('draw')&&!el.classList.contains('pg-n'))el.classList.add('fillin');});
 svg.querySelectorAll('text').forEach((t,i)=>{t.classList.add('fillin');t.style.setProperty('--d',i+4);});});
function show(n){cur=Math.max(0,Math.min(slides.length-1,n));slides.forEach((s,i)=>{s.classList.toggle('on',i===cur);});
 const s=slides[cur];s.classList.remove('on');void s.offsetWidth;s.classList.add('on');
 const p=s.querySelector('.prose');if(p){let fs=30;p.style.fontSize='';while(s.scrollHeight>s.clientHeight+1&&fs>18){fs-=2;p.style.fontSize=fs+'px';}}
 document.getElementById('count').textContent=(cur+1)+' / '+slides.length;
 document.getElementById('progress').style.width=((cur+1)/slides.length*100)+'%';
 try{history.replaceState(null,'','#'+(cur+1))}catch(e){}}
document.getElementById('prev').onclick=()=>show(cur-1);document.getElementById('next').onclick=()=>show(cur+1);
addEventListener('keydown',e=>{if(e.target.tagName==='INPUT')return;
 if(['ArrowRight','PageDown',' '].includes(e.key)){e.preventDefault();show(cur+1)}
 if(['ArrowLeft','PageUp'].includes(e.key)){e.preventDefault();show(cur-1)}
 if(e.key==='f'&&document.documentElement.requestFullscreen)document.documentElement.requestFullscreen().catch(()=>{});});
let x0=null;addEventListener('touchstart',e=>{x0=e.touches[0].clientX},{passive:true});
addEventListener('touchend',e=>{if(x0===null)return;const dx=e.changedTouches[0].clientX-x0;if(Math.abs(dx)>50)show(cur+(dx<0?1:-1));x0=null});
// Audio: the recorded clip when it exists, else the browser's English voice.
let audio=null;
function speak(text,btn){if(!('speechSynthesis' in window))return;speechSynthesis.cancel();const u=new SpeechSynthesisUtterance(text);u.lang='en-US';u.rate=.9;
 u.onend=()=>btn.classList.remove('playing');btn.classList.add('playing');speechSynthesis.speak(u);}
document.querySelectorAll('.say').forEach(b=>b.addEventListener('click',()=>{if(audio){audio.pause();audio=null}
 const clip=b.dataset.clip;document.querySelectorAll('.playing').forEach(p=>p.classList.remove('playing'));
 if(!clip){speak(b.dataset.say,b);return}
 audio=new Audio(clip);b.classList.add('playing');audio.onended=()=>b.classList.remove('playing');
 audio.play().catch(()=>{b.classList.remove('playing');speak(b.dataset.say,b)});}));
// Exercises
const norm=s=>s.toLowerCase().replace(/[\u2018\u2019]/g,"'").replace(/[.!?¿¡,]/g,'').replace(/\s+/g,' ').trim();
document.querySelectorAll('.options').forEach(g=>g.querySelectorAll('.opt').forEach(o=>o.onclick=()=>{
 o.classList.add(o.dataset.ok==='1'?'ok':'ko');}));
document.querySelectorAll('form.free').forEach(f=>f.onsubmit=e=>{e.preventDefault();const i=f.querySelector('input');
 const ok=i.dataset.accept.split('|').some(a=>norm(a)===norm(i.value));const v=f.nextElementSibling;
 v.textContent=ok?'¡Bien!':'Casi. Prueba otra vez o mira la respuesta.';v.style.color=ok?'var(--accent)':'var(--ink)';});
document.querySelectorAll('.reveal').forEach(b=>b.onclick=()=>{b.nextElementSibling.hidden=false});
show(parseInt(location.hash.slice(1)||'1',10)-1);
"""

INDEX = """<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Presentaciones · free english</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,400..800&family=Martian+Mono:wght@400..600&display=swap" rel="stylesheet">
<style>{css}
body{{padding:48px 16px 64px}}
header,main{{max-width:1100px;margin:0 auto}}
h1{{font-size:clamp(40px,7vw,72px);font-weight:800;letter-spacing:-.04em}}
h1 b{{color:var(--accent)}}
header p{{font-size:20px;margin-top:10px;max-width:700px}}
header nav{{margin-top:18px;font-family:var(--mono);font-size:15px;display:flex;gap:18px;flex-wrap:wrap}}
main{{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:18px;margin-top:36px}}
.lesson{{display:flex;flex-direction:column;gap:8px;padding:18px;border-radius:24px;background:var(--surface);color:var(--ink);text-decoration:none;box-shadow:0 1px 0 var(--line)}}
.lesson:hover{{box-shadow:inset 0 0 0 3px var(--accent)}}
.lesson .art-s{{height:120px;background:var(--bg);padding:10px}}
.lesson .kicker{{font-size:13px}}
.lesson b{{font-size:24px}}
.lesson span:last-child{{font-size:15px;color:var(--text-muted)}}
</style></head><body>
<header><h1>free <b>english</b> · presentaciones</h1><p>Una presentación por lección del nivel A1. Flechas o deslizar para avanzar; tecla F para pantalla completa.</p>
<nav><a href="ruta.html">Ver la ruta del curso</a></nav></header>
<main>{cards}</main></body></html>
"""


if __name__ == "__main__":
    args = sys.argv[1:]
    target = Path(args[args.index("--out") + 1]) if "--out" in args else OUT_DEFAULT
    main(target)
