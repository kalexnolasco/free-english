---
name: free-english-video
description: The video standard of free english. Every video, explainer, lesson clip, presentation or social short is made the same way, from videos/plantilla, with the kalexnolasco brand, Spanish narration, the standard intro and outro, and the HyperFrames loop (init, check, snapshot, draft render, watch, delivery). Narration goes through our OpenRouter ElevenLabs tool (tools/media), never HeyGen. Use it for "haz un vídeo", "vídeo de la lección", "explainer", "short", "reel", "presentación en vídeo", "anima esto", "render", or when checking a render with watch.
---

# free english video standard

Built on two open plugins
(`hyperframes@hyperframes` to build and render, `watch@claude-video` to check the result), enabled for this
repo in `.claude/settings.json`. What changes is the brand, the audience and where paid calls go.

## Where things live

- One folder per video: `videos/<name>/`, created by copying `videos/plantilla/` (never by editing the
  template for a single video).
- Versioned: the HTML, `compositions/`, `assets/fonts/` (with their OFL licence files), small SVGs, `meta.json`, a `guion.md` with the
  script. All of it is CC BY-SA 4.0 like the lessons.
- Not versioned (`.gitignore`): `node_modules/`, `renders/`, `.hyperframes/`, every `*.mp4`, `*.mp3`, `*.webm`.
  Finished videos go to the object store, as the rest of the media.

## Brand (never improvise it)

| Thing | Value |
|---|---|
| Ground / surface | `#f3f4f1` / `#fbfbf9` |
| Ink | `#0b0f0c` |
| Accent (green) | `#0b7a3e`, signal yellow `#f7c948` |
| Extra hues | the `--pg-*` colours of `packages/ui/tokens.css`, only for pictograms and part colours |
| Display face | Bricolage Grotesque, from `assets/fonts/` via `@font-face` |
| Labels, code, timings | Martian Mono, from `assets/fonts/` via `@font-face` |
| Theme | one light theme, no dark variant |
| Drawings | the pictograms of `content/pictograms/`, pasted inline (they read `--accent`, `--pg-*`) |

Copy the tokens from `videos/plantilla/index.html`; if `packages/ui/tokens.css` changes, update the template
in the same commit.

## Fixed structure

1. **Intro, 3 s** (`compositions/intro.html`): "free english" with "por kalexnolasco" and the green bar.
2. **Body** (`compositions/word.html` is the model): one idea per scene. Show the word, its pictogram and the sentence breaking into coloured parts
   with their Spanish gloss (the signature of the web app). Captions in Spanish always on.
3. **Outro, 3 s** (`compositions/outro.html`): "Compartir es vivir.", the CC BY-SA 4.0 line and "free english · un proyecto de
   kalexnolasco".

Formats: 1920×1080 at 30 fps for lessons; 1080×1920 for shorts (same scenes, stacked layout).
Presentations: build the deck with `/frontend-slides` or the Slides artifact using the same tokens, then
record it here if it must be a video.

## Narration and audio

- Language: Spanish for explanations, English only for the words and sentences being taught.
- English clips: reuse what is already rendered (`content/audio.json` keys, files under
  `apps/web/public/audio/`); copy the MP3 into `videos/<name>/assets/audio/`.
- New narration: `uv run free-english-tts --provider openrouter --model eleven --estimate …` first, show
  the price to Alex, then `--yes`. Voices: `sarah` (us), `alice` (uk) for English; `george` for the Spanish narrator. The key stays in
  `~/.config/openrouter/key` and is never printed.
- AI-generated video clips: only through OpenRouter `/api/v1/videos`, one video at a time, with the price and
  Alex's OK before the call.

## Never without Alex's OK

HeyGen sign-in, HeyGen generation or credits, `publish`, `share`, cloud, lambda or cloudrun renders, any
paid API call. Telemetry stays off (`HYPERFRAMES_NO_TELEMETRY=1`, `hyperframes telemetry disable`). `watch`
runs with the local engine only. No secrets, tokens, paths of `~/.config` or private data on screen: check
every frame with `watch` before delivery.

## Lesson videos: the generator

A lesson video is not built by hand: `uv run python videos/lesson_video.py content/lessons/<level>/<slug>.md
videos/<level>-<name>` writes the whole project from the lesson (cover, one scene per vocabulary item with
its pictogram and recorded US audio, the body's first table, intro and outro) and copies the MP3s from
`apps/web/public/audio` (record them first with `free-english-tts`). Then run the loop from step 3. Change
the look in the generator or the template, never in one generated video.

Spanish narration: write `narracion.txt` in the video folder (one line per scene: intro, cover, each word,
table, outro; explain in Spanish and leave the English to the recorded clips). `--narrate` shows the price,
`--narrate --yes` records the missing lines with George (ElevenLabs Multilingual v2, Alex's choice on
2026-11-25: OpenRouter has no native Spanish voice). The narrator speaks first; the English word appears and
sounds when he finishes.

## The loop

Launcher (the plugin pins 0.9.34):

```bash
HF="node $HOME/.claude/plugins/cache/hyperframes/hyperframes/0.9.34/skills/hyperframes/scripts/plugin-cli.mjs"
```

1. `cp -r videos/plantilla videos/<name>` and edit `meta.json` (`id`, `name`), then write `guion.md`.
2. Build the scenes, one file per scene in `compositions/` mounted from `index.html` with
   `data-composition-src` (lint warns otherwise). Each scene file declares the two `@font-face` rules; the
   tokens live once in `index.html`. Keep reading text at 28 px or more and the title on screen at 0 s
   (`check` flags both). HyperFrames contract: every timed element has `class="clip"`, `data-start`,
   `data-duration`; the timeline is registered in `window.__timelines["main"]`; use `fromTo`; no
   `Date.now()`, no unseeded random.
3. `$HF lint` and `$HF check --json` in the video folder; fix every error.
4. `$HF snapshot` and look at the stills.
5. `$HF render --quality draft`, then check it with `watch` (frames and transcript, local engine).
6. `$HF render --quality delivery` only when the draft is right. Send Alex the render or stills.

New machine: ffmpeg, Node 22+, yt-dlp, and `watch`'s `setup.py --engine local`.
