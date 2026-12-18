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
import MarkdownText from "./MarkdownText";

const VISUAL_SERIES = [
  "var(--visual-1)",
  "var(--visual-2)",
  "var(--visual-3)",
  "var(--visual-4)",
  "var(--visual-5)",
  "var(--visual-6)",
] as const;

const seriesColor = (index: number) =>
  VISUAL_SERIES[index % VISUAL_SERIES.length];

const TONE_TEXT: Record<UITone, string> = {
  default: "text-visual-foreground",
  positive: "text-visual-positive",
  warning: "text-visual-warning",
  danger: "text-visual-negative",
  info: "text-visual-info",
};

const TONE_BADGE: Record<UITone, string> = {
  default: "text-visual-muted",
  positive: "text-visual-positive",
  warning: "text-visual-warning",
  danger: "text-visual-negative",
  info: "text-visual-info",
};

function VisualBadge({ label, tone }: { label: string; tone: UITone }) {
  return (
    <span
      className={`inline-flex rounded bg-visual-grid px-2 py-0.5 text-app font-semibold ${TONE_BADGE[tone]}`}
    >
      {label}
    </span>
  );
}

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
      {data.map((point, index) => (
        <div key={point.label} className="flex items-center gap-3 text-xs">
          <span className="w-36 shrink-0 truncate text-visual-muted">{point.label}</span>
          <div className="h-2.5 min-w-0 flex-1 overflow-hidden rounded-full bg-visual-grid">
            <div
              className="h-full rounded-full"
              style={{
                width: `${Math.max(2, (point.value / max) * 100)}%`,
                background: seriesColor(index),
              }}
            />
          </div>
          <span className="w-14 shrink-0 text-right tabular-nums text-visual-muted">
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
    <div className="overflow-hidden rounded-xl bg-visual-surface">
      <table className="w-full text-sm">
        <thead>
          <tr className="text-left text-app font-bold uppercase tracking-wider text-visual-subtle">
            {columns.map((column) => <th key={column} className="px-3 py-2">{column}</th>)}
          </tr>
        </thead>
        <tbody>
          {data.slice(0, 8).map((row, index) => (
            <tr key={index} className="[&:not(:first-child)]:border-t border-visual-border">
              {columns.map((column) => (
                <td key={column} className="px-3 py-2 text-xs text-visual-muted">{String(row[column] ?? "—")}</td>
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
        <Grid horizontal vertical={false} stroke="var(--visual-grid)" />
        <Area dataKey={valueKey} fill="var(--visual-1)" fillOpacity={0.6} gradientToOpacity={0.2} strokeWidth={3} />
        <ChartTooltip />
      </AreaChart>
    );
  }
  if (capability === "line_chart" || capability === "live_line_chart" || capability === "sparkline") {
    return (
      <BklitLineChart aspectRatio={aspect} data={points} xDataKey={labelKey} margin={margin}>
        <Grid horizontal vertical={false} stroke="var(--visual-grid)" />
        <Line dataKey={valueKey} showMarkers stroke="var(--visual-1)" strokeWidth={3} />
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
        <Grid horizontal vertical={false} stroke="var(--visual-grid)" />
        <Bar
          dataKey={valueKey}
          fill="var(--visual-1)"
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
          {points.map((point, index) => (
            <Ring
              key={String(point[labelKey])}
              index={index}
              color={seriesColor(index)}
            />
          ))}
        </RingChart>
      </div>
    );
  }

  return (
    <div className="space-y-2">
      <VisualBadge label={capability.replace(/_/g, " ")} tone="info" />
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
        <div className="rounded-2xl bg-visual-surface ring-1 ring-visual-border">
          {node.title && (
            <div className="border-b border-visual-border px-4 py-2.5 text-xs font-bold text-visual-foreground">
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
            node.tone ? TONE_TEXT[node.tone] : "text-visual-foreground"
          }`}
        >
          <MarkdownText content={node.content} />
        </div>
      );

    case "Metric":
      return (
        <div className="rounded-2xl bg-visual-surface p-4">
          <div className="text-app font-bold uppercase tracking-wider text-visual-subtle">
            {node.label}
          </div>
          <div className="mt-1 flex items-center gap-2">
            <span className="text-xl font-extrabold tabular-nums text-visual-foreground">{node.value}</span>
            {node.delta && (
              <VisualBadge label={node.delta} tone={node.tone ?? "default"} />
            )}
          </div>
        </div>
      );

    case "List":
      return (
        <ul className="overflow-hidden rounded-xl bg-visual-surface">
          {node.items.map((entry, index) => (
            <li
              key={`${entry.title}-${index}`}
              className="flex items-center justify-between gap-3 px-4 py-2.5 text-sm [&:not(:first-child)]:border-t border-visual-border"
            >
              <span className="truncate font-medium text-visual-foreground">{entry.title}</span>
              {entry.detail && <span className="shrink-0 text-xs text-visual-muted">{entry.detail}</span>}
            </li>
          ))}
        </ul>
      );

    case "Table":
      return (
        <div>
          {node.title && (
            <div className="px-1 pb-2 text-xs font-bold text-visual-foreground">{node.title}</div>
          )}
          <div className="overflow-hidden rounded-xl bg-visual-surface">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-app font-bold uppercase tracking-wider text-visual-subtle">
                  {node.columns.map((column) => (
                    <th key={column} className="px-3 py-2">
                      {column}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {node.rows.map((row, rowIndex) => (
                  <tr key={rowIndex} className="border-t border-visual-border">
                    {row.map((cell, cellIndex) => (
                      <td key={cellIndex} className="px-3 py-2 text-visual-muted">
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
            <div className="px-1 pb-2 text-xs font-bold text-visual-foreground">{node.title}</div>
          )}
          <BarChart data={node.data} unit={node.unit} />
        </div>
      );

    case "Visual":
      return (
        <div>
          {node.title && (
            <div className="px-1 pb-2 text-xs font-bold text-visual-foreground">{node.title}</div>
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
      return <VisualBadge label={node.label} tone={node.tone ?? "default"} />;

    case "Button":
      return (
        <button
          type="button"
          onClick={() => onAction?.(node.action ?? node.label, node.label)}
          className={
            node.variant === "secondary"
              ? "inline-flex h-9 items-center rounded-full border border-visual-border bg-visual-surface px-4 text-xs font-semibold text-visual-foreground transition-colors hover:bg-app-hover"
              : "inline-flex h-9 items-center rounded-full bg-app-accent px-4 text-xs font-semibold text-app-accent-foreground transition-colors hover:bg-app-accent-strong"
          }
        >
          {node.label}
        </button>
      );

    case "Divider":
      return <hr className="border-visual-border" />;

    default:
      return (
        <p className="text-sm text-visual-subtle">Unsupported component — skipped.</p>
      );
  }
}
