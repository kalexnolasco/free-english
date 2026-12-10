# Design: the bench

The web app looks and behaves like a workbench or a measuring instrument, not like a course catalogue.
A lesson is a figure (`Fig. 01`); its phrases are parts you play, slow down and take apart.

- **Brand**: kalexnolasco. Black ink on a light sheet, green first (`--accent`): the primary action and "this is
  what the word names". One appearance only, no dark theme.
- **Tokens**: `packages/ui/tokens.css` is the only place with raw colours. Beside green there is a colour family
  (`--hue-*` for text and tints, `--pg-*` for bright pictogram fills): blue, coral, violet, orange and yellow.
  Yellow (`--signal`) marks "sounding now"; red only marks a failed test.
- **Type**: Bricolage Grotesque (reading and display) and Martian Mono (labels, counts, states, pills), both
  self-hosted through `@fontsource-variable/*` so the PWA works offline. Mono is for the measured layer only.
- **Shape**: 1px ink frames, 4px corners, pill controls, a dot grid on the stage. No shadows, gradients or cards.
- **Navigation**: under 62rem, four tabs in a bar at the bottom (Inicio, Temario, Repasar, Dibujos); wider, the same
  places are links at the top and the syllabus is the side column.
- **Language**: the interface and the explanations are in Spanish; English text carries `lang="en"`.
- **Signature interaction**: "Despiece" spreads a sentence into labelled parts with their literal gloss
  (`breakdown` in the lesson frontmatter); each part takes the next colour of the family, and the spoken part lights up in yellow while the browser voice reads it.
- **Motion**: only the exploded view and state changes move, with `--ease-out`; reduced motion is respected.
- **Honesty**: the syllabus (`content/curriculum.json`) shows planned lessons as "sin escribir"; nothing claims
  content that does not exist.
- **Pictograms**: every word has a drawing (`image` in the lesson frontmatter, files in `content/pictograms`).
  One system: 120x120 sheet, 3px ink line, green for what the word names, grey for what only accompanies it,
  yellow and orange for light, sound or a question; things keep their own colours. The web lists them all at `/pictograms/`.
