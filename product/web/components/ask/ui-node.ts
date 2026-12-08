/**
 * The generative-UI grammar: the only shapes the model may emit through the
 * `render_ui` tool. Every leaf maps to a trusted component (kokonutui,
 * shadcn primitives, shared/ui) — the model composes, never draws pixels.
 */

export type UITone = "default" | "positive" | "warning" | "danger" | "info";

export type UINode =
  | {
      component: "Stack";
      direction?: "row" | "col";
      gap?: number;
      children: UINode[];
    }
  | { component: "Grid"; columns?: number; children: UINode[] }
  | { component: "Card"; title?: string; children: UINode[] }
  | {
      component: "Text";
      content: string;
      size?: "xs" | "sm" | "base";
      tone?: UITone;
    }
  | {
      component: "Metric";
      label: string;
      value: string;
      delta?: string;
      tone?: UITone;
    }
  | {
      component: "List";
      items: { title: string; detail?: string }[];
    }
  | { component: "Table"; title?: string; columns: string[]; rows: string[][] }
  | {
      component: "Chart";
      title?: string;
      /** Horizontal bars, scaled to the largest value. */
      data: { label: string; value: number }[];
      unit?: string;
    }
  | {
      component: "Visual";
      title?: string;
      capability: string;
      data: Record<string, unknown>[];
      label_key: string;
      value_key: string;
      confidence?: number;
    }
  | { component: "Badge"; label: string; tone?: UITone }
  | {
      component: "Button";
      label: string;
      /** Action id routed back to the assistant / app. */
      action?: string;
      variant?: "primary" | "secondary";
    }
  | { component: "Divider" };

const COMPONENTS = [
  "Stack",
  "Grid",
  "Card",
  "Text",
  "Metric",
  "List",
  "Table",
  "Chart",
  "Visual",
  "Badge",
  "Button",
  "Divider",
] as const;

export function isUINode(value: unknown): value is UINode {
  return (
    typeof value === "object" &&
    value !== null &&
    "component" in value &&
    (COMPONENTS as readonly string[]).includes(
      (value as { component: string }).component
    )
  );
}

/** The tool description handed to the model when wiring the real API. */
export const RENDER_UI_TOOL_SPEC = `Tool: render_ui
Renders the assistant's reply as UI. Emit ONE UINode tree. Components:
- Stack { direction: "row"|"col", gap?: number, children } — layout container
- Grid { columns?: number, children } — equal-width columns
- Card { title?, children } — grouped surface
- Text { content, size?: "xs"|"sm"|"base", tone?: "default"|"positive"|"warning"|"danger"|"info" }
- Metric { label, value, delta?, tone? } — KPI card
- List { items: [{ title, detail? }] }
- Table { title?, columns: string[], rows: string[][] }
- Chart { title?, data: [{ label, value }], unit? } — horizontal bars, auto-scaled
- Visual { title?, capability, data, label_key, value_key } — Bklit visual selected by the decision model
- Badge { label, tone? }
- Button { label, action?, variant?: "primary"|"secondary" } — action id comes back to you
- Divider {}
Rules: 1–3 top-level Cards max; prefer Metric+Chart+Table for status questions; every number must come from tool results, never invented.`;
