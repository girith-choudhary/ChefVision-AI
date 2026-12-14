"use client";

import type { UINode, UITone } from "./ui-node";
import AreaChart, { Area } from "@/components/charts/area-chart";
import BklitBarChart from "@/components/charts/bar-chart";
import Bar from "@/components/charts/bar";
import BklitLineChart, { Line } from "@/components/charts/line-chart";
import Grid from "@/components/charts/grid";
import ChartTooltip from "@/components/charts/tooltip/chart-tooltip";
import BarYAxis from "@/components/charts/bar-y-axis";
import RingChart from "@/components/charts/ring-chart";
import Ring from "@/components/charts/ring";
import { StatusBadge, type Tone } from "../shared/ui";
import MarkdownText from "./MarkdownText";

const TONE_TEXT: Record<UITone, string> = {
  default: "text-slate-700 dark:text-zinc-300",
  positive: "text-emerald-700 dark:text-emerald-400",
  warning: "text-amber-700 dark:text-amber-400",
  danger: "text-rose-700 dark:text-rose-400",
  info: "text-sky-700 dark:text-sky-400",
};

const TONE_BADGE: Record<UITone, Tone> = {
  default: "slate",
  positive: "emerald",
  warning: "amber",
  danger: "rose",
  info: "sky",
};

const TEXT_SIZE = { xs: "text-xs", sm: "text-sm", base: "text-app" };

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
          <span className="w-36 shrink-0 truncate text-slate-600 dark:text-zinc-300">{point.label}</span>
          <div className="h-2.5 min-w-0 flex-1 overflow-hidden rounded-full bg-slate-100 dark:bg-zinc-800">
            <div
              className="h-full rounded-full bg-slate-900/80"
              style={{ width: `${Math.max(2, (point.value / max) * 100)}%` }}
            />
          </div>
          <span className="w-14 shrink-0 text-right tabular-nums text-slate-500 dark:text-zinc-400">
            {point.value}
            {unit ? ` ${unit}` : ""}
          </span>
        </div>
      ))}
    </div>
  );
}

function VisualTable({
  data,
  labelKey,
  valueKey,
}: {
  data: Record<string, unknown>[];
  labelKey: string;
  valueKey: string;
}) {
  const columns = Object.keys(data[0]).slice(0, 5);
  if (!columns.includes(valueKey)) columns[columns.length - 1] = valueKey;
  return (
    <div className="overflow-hidden rounded-xl bg-slate-50 dark:bg-zinc-900">
      <table className="w-full text-sm">
        <thead>
          <tr className="text-left text-app font-bold uppercase tracking-wider text-slate-400 dark:text-zinc-500">
            {columns.map((column) => <th key={column} className="px-3 py-2">{column}</th>)}
          </tr>
        </thead>
        <tbody>
          {data.slice(0, 8).map((row, index) => (
            <tr key={index} className="[&:not(:first-child)]:border-t border-slate-100 dark:border-white/10">
              {columns.map((column) => (
                <td key={column} className="px-3 py-2 text-xs text-slate-600 dark:text-zinc-300">{String(row[column] ?? "—")}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function VisualNode({
  capability,
  data,
  labelKey,
  valueKey,
}: {
  capability: string;
  data: Record<string, unknown>[];
  labelKey: string;
  valueKey: string;
}) {
  const points = data
    .filter((row) => typeof row[valueKey] === "number" && Number.isFinite(row[valueKey]))
    .slice(0, 12);

  if (capability === "table" || points.length < 2) {
    return <VisualTable data={data} labelKey={labelKey} valueKey={valueKey} />;
  }

  const aspect = "16 / 7";
  const margin = { top: 24, right: 24, bottom: 24, left: 24 };

  if (capability === "area_chart") {
    return (
      <AreaChart aspectRatio={aspect} data={points} xDataKey={labelKey} margin={margin}>
        <Grid horizontal vertical={false} />
        <Area dataKey={valueKey} fill="var(--chart-1)" fillOpacity={0.6} gradientToOpacity={0.2} strokeWidth={3} />
        <ChartTooltip />
      </AreaChart>
    );
  }
  if (capability === "line_chart" || capability === "live_line_chart" || capability === "sparkline") {
    return (
      <BklitLineChart aspectRatio={aspect} data={points} xDataKey={labelKey} margin={margin}>
        <Grid horizontal vertical={false} />
        <Line dataKey={valueKey} showMarkers stroke="var(--chart-2)" strokeWidth={3} />
        <ChartTooltip />
      </BklitLineChart>
    );
  }
  if (capability === "bar_chart" || capability === "waterfall_chart" || capability === "profit_loss_line") {
    const categoricalPoints = points.slice(0, 8);
    const labelWidth = Math.min(
      180,
      Math.max(
        80,
        Math.max(...categoricalPoints.map((point) => String(point[labelKey]).length)) * 7 + 24
      )
    );

    return (
      <BklitBarChart
        aspectRatio={categoricalPoints.length > 5 ? "16 / 9" : aspect}
        data={categoricalPoints}
        xDataKey={labelKey}
        orientation="horizontal"
        margin={{ ...margin, left: labelWidth, right: 64 }}
      >
        <Grid horizontal vertical={false} />
        <Bar
          dataKey={valueKey}
          fill="var(--chart-1)"
          lineCap="round"
          showValue
        />
        <BarYAxis showAllLabels maxLabels={8} />
        <ChartTooltip />
      </BklitBarChart>
    );
  }
  if (capability === "ring_chart" || capability === "radial_chart" || capability === "gauge") {
    const maxValue = Math.max(...points.map((point) => Number(point[valueKey])), 1) * 1.2;
    return (
      <div className="h-64">
        <RingChart data={points.map((point) => ({
          label: String(point[labelKey]),
          value: Number(point[valueKey]),
          maxValue,
        }))}>
          {points.map((point, index) => <Ring key={String(point[labelKey])} index={index} />)}
        </RingChart>
      </div>
    );
  }

  return (
    <div className="space-y-2">
      <StatusBadge label={capability.replace(/_/g, " ")} tone="sky" />
      <BarChart
        data={points.map((point) => ({
          label: String(point[labelKey]),
          value: Number(point[valueKey]),
        }))}
      />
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
        <div className="rounded-2xl bg-white ring-1 ring-slate-200 dark:bg-zinc-900 dark:ring-white/10">
          {node.title && (
            <div className="border-b border-slate-100 px-4 py-2.5 text-xs font-bold text-slate-800 dark:border-white/10 dark:text-zinc-100">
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
            node.tone ? TONE_TEXT[node.tone] : "text-black dark:text-white"
          }`}
        >
          <MarkdownText content={node.content} />
        </div>
      );

    case "Metric":
      return (
        <div className="rounded-2xl bg-slate-50 p-4 dark:bg-zinc-900">
          <div className="text-app font-bold uppercase tracking-wider text-slate-400 dark:text-zinc-500">
            {node.label}
          </div>
          <div className="mt-1 flex items-center gap-2">
            <span className="text-xl font-extrabold tabular-nums text-slate-900 dark:text-white">{node.value}</span>
            {node.delta && (
              <StatusBadge label={node.delta} tone={TONE_BADGE[node.tone ?? "default"]} />
            )}
          </div>
        </div>
      );

    case "List":
      return (
        <ul className="overflow-hidden rounded-xl bg-slate-50 dark:bg-zinc-900">
          {node.items.map((entry, index) => (
            <li
              key={`${entry.title}-${index}`}
              className="flex items-center justify-between gap-3 px-4 py-2.5 text-sm [&:not(:first-child)]:border-t border-slate-100 dark:border-white/10"
            >
              <span className="truncate font-medium text-slate-800 dark:text-zinc-100">{entry.title}</span>
              {entry.detail && <span className="shrink-0 text-xs text-slate-500 dark:text-zinc-400">{entry.detail}</span>}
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
                <tr className="text-left text-app font-bold uppercase tracking-wider text-slate-400">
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

    case "Visual":
      return (
        <div>
          {node.title && (
            <div className="px-1 pb-2 text-xs font-bold text-slate-800">{node.title}</div>
          )}
          <VisualNode
            capability={node.capability}
            data={node.data}
            labelKey={node.label_key}
            valueKey={node.value_key}
          />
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
