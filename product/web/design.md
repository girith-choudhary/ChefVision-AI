# ChefVision AI — Product UI Design Guide

This document defines the **primary CSS/design packages** for the `product/` app and the
rules for building UI. The goal: **always drift to ready-made solutions first** — pull
battle-tested components from our chosen libraries instead of writing custom UI from
scratch.

Current stack: Next.js 15 (App Router) · React 19 · Tailwind CSS v4 · lucide-react icons.

---

## Primary design packages

These three are the default toolkit. Every new screen, widget, chart, or animation
should start here.

### 1. Bklit UI — charts & data visualization — [bklitui.com](https://bklitui.com) ([docs](https://bklit.com/docs))

Composable chart components built on top of shadcn/ui, distributed as a shadcn
registry (`@bklit`). Use for **any chart, graph, or data-viz** — do not hand-roll SVG charts.

- Line, area, bar, ring, and radar charts; composable legend system
- Animations powered by Motion out of the box
- Install as source you own:

```bash
npx shadcn@latest add @bklit/line-chart
npx shadcn@latest add @bklit/area-chart
npx shadcn@latest add @bklit/bar-chart
```

Package alternative: `npm install @bklitui/ui` → `import { LineChart, Line, Grid } from "@bklitui/ui/charts"`.

### 2. Kokonut UI — components, blocks & templates — [kokonutui.com](https://kokonutui.com)

Open-source collection of polished components (cards, heroes, app screens, AI-pattern
components, full templates) built with Tailwind CSS v4, shadcn/ui, and Motion.
Use for **any standard UI piece**: cards, modals, onboarding flows, hero sections, dashboards.

- shadcn/ui registry — every component lands as source in your repo, dependencies installed
- Install via the `@kokonutui` namespace:

```bash
# once: add "@kokonutui" to "registries" in components.json
npx shadcn@latest add @kokonutui/<component-name>
```

- Components are written to `components/kokonutui/` — the code is yours to restyle
- Pro tier (paid) adds premium blocks and full templates; same CLI workflow

### 3. Motion — animation — [motion.dev](https://motion.dev)

The animation library for React (formerly Framer Motion). The animation primitive
**both** libraries above are built on. Use for **all motion work**: enter/exit
transitions, layout animations, scroll effects, gestures.

```bash
npm install motion
```

```tsx
import { motion, AnimatePresence } from "motion/react";
```

Rules of thumb:
- Prefer `<motion.div>` declarative props over manual keyframes
- Use `AnimatePresence` for mounting/unmounting (dropdowns, modals, list changes)
- Keep durations subtle for app UI (150–300ms); save springy/large motion for marketing

---

## The ready-made-first rule

When building any UI, **always drift to ready-made solutions** in this order:

1. **Reuse** — does an equivalent component already exist in `product/components/`?
   Check `components/pages/`, `components/shared/ui.tsx`, and `lib/page-registry.ts` first.
2. **Registry** — does Bklit UI or Kokonut UI have it? Install it via the CLI
   (chart → Bklit; component/block → Kokonut). Restyle the copied source to match our
   theme rather than building new.
3. **shadcn/ui primitives** — if neither has it, add the base shadcn/ui component and
   compose.
4. **Custom build** — last resort. If you write a non-trivial component by hand, state
   why the libraries couldn't cover it (in a PR/comment), and prefer composing it from
   Motion + Tailwind so it stays consistent.

For AI agents and codegen: both libraries are reachable through the
[shadcn MCP server](https://ui.shadcn.com/docs/mcp), so agents can search and install
components directly.

---

## Project conventions

- **Theming:** every color comes from the palette in `web/styles/`.
  - `styles/light/palette.css` and `styles/dark/palette.css` are the only place
    color values are defined (`--palette-*`).
  - `app/globals.css` maps them to semantic Tailwind utilities
    (`bg-app-bg`, `bg-app-panel`, `text-app-fg`, `text-app-muted`,
    `border-app-border`, `bg-app-hover`, `text-app-accent`, …), to the shadcn tokens
    (`--background`, `--card`, `--primary`, `--ring`, …), and to the chart tokens.
  - Use the semantic utilities or shadcn primitives. Never hardcode a hex/rgb/oklch
    value or a raw palette class (`slate-*`, `zinc-*`, `blue-*`, `emerald-*`) in a
    component.
- **Fonts:** Inter (body) and Plus Jakarta Sans (`font-display`) — already wired in
  `app/layout.tsx`.
- **Icons:** lucide-react only (`Search`, `Bell`, etc.).
- **Where copied components go:** registry components install to
  `components/kokonutui/` / `components/bklit/` by default — keep that layout; app
  screens stay in `components/pages/<area>/`.
- **Styling:** Tailwind v4 utility classes; the `cn()` helper for conditional classes.
- **Scope:** build only what was asked. Components should be minimal, not verbose:
  no speculative props or variants, no extra abstractions, dead code, comments, or
  unrequested UI and copy. Prefer the smallest implementation that fits the
  existing patterns.
