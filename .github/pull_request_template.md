## What and why

<!-- One or two sentences. Link the issue: "Closes #12". -->

## Checklist

- [ ] Commits follow `:emoji: [TYPE] Subject` and touch only this change's files
- [ ] `uv run ruff check`, `uv run ruff format --check` and `uv run pytest` pass
- [ ] `pnpm check` and `pnpm build` pass (if `apps/web`, `packages/ui` or `content/` changed)
- [ ] The README or guide that describes what changed is updated in the same pull request
- [ ] A user-visible change has a line under `Unreleased` in `CHANGELOG.md`
- [ ] New content is original or may be published under CC BY-SA 4.0, and you are in its `authors`
