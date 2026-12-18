# AGENTS.md

## Project

- The app is in `web/` (Next.js 15, React 19, Tailwind CSS v4).
- Read `web/design.md` before building UI.

## Styles and palette

All UI color comes from `web/styles/`:

- `web/styles/light/palette.css` — light-mode values, scoped to `:root, .light`.
- `web/styles/dark/palette.css` — dark-mode values, scoped to `.dark`.
- Both files define the same `--palette-*` token names. Never add a token to one
  file without adding it to the other.

Token families:

- Surfaces: `--palette-bg`, `--palette-surface`, `--palette-panel`,
  `--palette-elevated`.
- Text: `--palette-foreground`, `--palette-muted`, `--palette-subtle`.
- Lines and states: `--palette-border`, `--palette-input`, `--palette-hover`,
  `--palette-active`, `--palette-ring`.
- Brand: `--palette-accent`, `--palette-accent-strong`,
  `--palette-accent-soft`, `--palette-accent-foreground`, `--palette-danger`.
- Data visualization: `--palette-chart-*`.
- Visual generation (chat): `--palette-visual-*` — fixed-order series
  `--palette-visual-1..6`, plus surface, border, foreground, muted, subtle,
  positive, negative, warning, info, and grid roles. Every generated visual
  uses these tokens; series colors are assigned by index, never chosen
  per-render.

`web/app/globals.css` imports both palette files and maps them to semantic
Tailwind utilities (`bg-app-panel`, `text-app-muted`, `border-app-border`, …),
shadcn tokens (`--background`, `--card`, `--primary`, `--ring`, …), and chart
tokens.

Rules:

- Use semantic utilities or shadcn primitives.
- Do not hardcode hex/rgb/oklch values or raw palette classes (`slate-*`,
  `zinc-*`, `blue-*`, `emerald-*`) in components.
- To add a color: define it in both palette files, map it in `globals.css`, then
  use the semantic utility.
- Keep components minimal: build only what was asked, with no speculative props,
  variants, abstractions, or extra UI.
