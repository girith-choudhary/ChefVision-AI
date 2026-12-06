"use client";

import type { UINode, UITone } from "./ui-node";
import { StatusBadge, type Tone } from "../shared/ui";
import MarkdownText from "./MarkdownText";

const TONE_TEXT: Record<UITone, string> = {
  default: "text-slate-700",
  positive: "text-emerald-700",
  warning: "text-amber-700",
  danger: "text-rose-700",
  info: "text-sky-700",
};

const TONE_BADGE: Record<UITone, Tone> = {
  default: "slate",
  positive: "emerald",
  warning: "amber",
  danger: "rose",
  info: "sky",
};

const TEXT_SIZE = { xs: "text-xs", sm: "text-sm", base: "text-[15px]" };

function BarChart({
  data,
  unit,
}: {
  data: { label: string; value: number }[];
  unit?: string;
}) {
  const max = Math.max(...data.map((d) => d.value), 1);
  return (
    <div className="space-y-2">
      {data.map((point) => (
        <div key={point.label} className="flex items-center gap-3 text-xs">
          <span className="w-36 shrink-0 truncate text-slate-600">{point.label}</span>
          <div className="h-2.5 min-w-0 flex-1 overflow-hidden rounded-full bg-slate-100">
            <div
              className="h-full rounded-full bg-slate-900/80"
              style={{ width: `${Math.max(2, (point.value / max) * 100)}%` }}
            />
          </div>
          <span className="w-14 shrink-0 text-right tabular-nums text-slate-500">
            {point.value}
            {unit ? ` ${unit}` : ""}
          </span>
        </div>
      ))}
    </div>
  );
}

export default function RenderNode({
  node,
  onAction,
}: {
  node: UINode;
  depth?: number;
  onAction?: (action: string, label: string) => void;
}) {
  switch (node.component) {
    case "Stack":
      return (
        <div
          className={
            node.direction === "row"
              ? `flex flex-row items-center ${node.gap ? `gap-${node.gap}` : "gap-3"}`
              : `flex flex-col ${node.gap ? `gap-${node.gap}` : "gap-3"}`
          }
        >
          {node.children.map((child, index) => (
            <RenderNode key={index} node={child} onAction={onAction} />
          ))}
        </div>
      );

    case "Grid":
      return (
        <div
          className="grid gap-3"
          style={{ gridTemplateColumns: `repeat(${node.columns ?? 2}, minmax(0, 1fr))` }}
        >
          {node.children.map((child, index) => (
            <RenderNode key={index} node={child} onAction={onAction} />
          ))}
        </div>
      );

    case "Card":
      return (
        <div className="rounded-2xl bg-white ring-1 ring-slate-200">
          {node.title && (
            <div className="border-b border-slate-100 px-4 py-2.5 text-xs font-bold text-slate-800">
              {node.title}
            </div>
          )}
          <div className="space-y-3 p-4">
            {node.children.map((child, index) => (
              <RenderNode key={index} node={child} onAction={onAction} />
            ))}
          </div>
        </div>
      );

    case "Text":
      return (
        <div
          className={`${TEXT_SIZE[node.size ?? "base"]} ${
            node.tone ? TONE_TEXT[node.tone] : "text-slate-700"
          }`}
        >
          <MarkdownText content={node.content} />
        </div>
      );

    case "Metric":
      return (
        <div className="rounded-2xl bg-slate-50 p-4">
          <div className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
            {node.label}
          </div>
          <div className="mt-1 flex items-center gap-2">
            <span className="text-xl font-extrabold tabular-nums text-slate-900">{node.value}</span>
            {node.delta && (
              <StatusBadge label={node.delta} tone={TONE_BADGE[node.tone ?? "default"]} />
            )}
          </div>
        </div>
      );

    case "List":
      return (
        <ul className="overflow-hidden rounded-xl bg-slate-50">
          {node.items.map((entry, index) => (
            <li
              key={`${entry.title}-${index}`}
              className="flex items-center justify-between gap-3 px-4 py-2.5 text-sm [&:not(:first-child)]:border-t border-slate-100"
            >
              <span className="truncate font-medium text-slate-800">{entry.title}</span>
              {entry.detail && <span className="shrink-0 text-xs text-slate-500">{entry.detail}</span>}
            </li>
          ))}
        </ul>
      );

    case "Table":
      return (
        <div>
          {node.title && (
            <div className="px-1 pb-2 text-xs font-bold text-slate-800">{node.title}</div>
          )}
          <div className="overflow-hidden rounded-xl bg-slate-50">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-[10px] font-bold uppercase tracking-wider text-slate-400">
                  {node.columns.map((column) => (
                    <th key={column} className="px-3 py-2">
                      {column}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {node.rows.map((row, rowIndex) => (
                  <tr key={rowIndex} className="border-t border-slate-200/70">
                    {row.map((cell, cellIndex) => (
                      <td key={cellIndex} className="px-3 py-2 text-slate-600">
                        {cell}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      );

    case "Chart":
      return (
        <div>
          {node.title && (
            <div className="px-1 pb-2 text-xs font-bold text-slate-800">{node.title}</div>
          )}
          <BarChart data={node.data} unit={node.unit} />
        </div>
      );

    case "Badge":
      return <StatusBadge label={node.label} tone={TONE_BADGE[node.tone ?? "default"]} />;

    case "Button":
      return (
        <button
          type="button"
          onClick={() => onAction?.(node.action ?? node.label, node.label)}
          className={
            node.variant === "secondary"
              ? "inline-flex h-9 items-center rounded-full border border-slate-200 bg-white px-4 text-xs font-semibold text-slate-700 transition-colors hover:bg-slate-50"
              : "inline-flex h-9 items-center rounded-full bg-slate-900 px-4 text-xs font-semibold text-white transition-colors hover:bg-slate-700"
          }
        >
          {node.label}
        </button>
      );

    case "Divider":
      return <hr className="border-slate-200" />;

    default:
      return (
        <p className="text-sm text-slate-400">Unsupported component — skipped.</p>
      );
  }
}
