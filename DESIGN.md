# Design: the bench

The web app looks and behaves like a workbench or a measuring instrument, not like a course catalogue.
A lesson is a figure (`Fig. 01`); its phrases are parts you play, slow down and take apart.

- **Tokens**: `packages/ui/tokens.css` is the only place with raw colours. Light is cool drafting film (`--bg`) with
  ink (`--ink`); dark is the same sheet at night. One cobalt (`--accent`) for the primary action and the exploded
  view, one amber (`--signal`) only for "sounding now", green and red only for test results.
- **Type**: Bricolage Grotesque (reading and display) and Martian Mono (labels, counts, states, pills), both
  self-hosted through `@fontsource-variable/*` so the PWA works offline. Mono is for the measured layer only.
- **Shape**: 1px ink frames, 4px corners, pill controls, a dot grid on the stage. No shadows, gradients or cards.
- **Language**: the interface and the explanations are in Spanish; English text carries `lang="en"`.
- **Signature interaction**: "Despiece" spreads a sentence into labelled parts with their literal gloss
  (`breakdown` in the lesson frontmatter); the spoken part lights up in amber while the browser voice reads it.
- **Motion**: only the exploded view and state changes move, with `--ease-out`; reduced motion is respected.
- **Honesty**: the syllabus (`content/curriculum.json`) shows planned lessons as "sin escribir"; nothing claims
  content that does not exist.
- **Pictograms**: every word has a drawing (`image` in the lesson frontmatter, files in `content/pictograms`).
  One system: 120x120 sheet, 3px ink line, cobalt for what the word names, grey for what only accompanies it,
  amber for light, sound or a question. The web lists them all at `/pictograms/`.
