"use client";

import { ArrowDownRight, ArrowUpRight } from "lucide-react";
import { Area, AreaChart } from "@/components/charts/area-chart";
import Bar from "@/components/charts/bar";
import BarChart from "@/components/charts/bar-chart";
import { BarXAxis } from "@/components/charts/bar-x-axis";
import { BarYAxis } from "@/components/charts/bar-y-axis";
import { ChartStatFlow } from "@/components/charts/chart-stat-flow";
import { ChartTooltip } from "@/components/charts/tooltip/chart-tooltip";
import { Grid } from "@/components/charts/grid";
import { Line, LineChart } from "@/components/charts/line-chart";
import { PageHeader } from "../../shared/ui";

const costFigures = [
  { label: "Cost per cover", value: 8.42, prefix: "$", change: -2.1, detail: "Last 7 days" },
  { label: "Food cost", value: 31.2, suffix: "%", change: 0.7, detail: "Target: 30%" },
  { label: "Gross margin", value: 68.8, suffix: "%", change: -0.7, detail: "Menu average" },
  { label: "Inventory turns", value: 4.8, suffix: "×", change: 2.4, detail: "Weekly pace" },
];

const productMargins = [
  { name: "Salmon", margin: 66.8 },
  { name: "Risotto", margin: 72.4 },
  { name: "Short Rib", margin: 58.2 },
  { name: "Caesar", margin: 74.6 },
  { name: "Burrata", margin: 69.8 },
  { name: "Tiramisu", margin: 78.2 },
];

const costTrend = [
  { date: new Date("2026-11-27"), foodCost: 30.2, laborCost: 27.8 },
  { date: new Date("2026-11-28"), foodCost: 31.6, laborCost: 28.2 },
  { date: new Date("2026-11-29"), foodCost: 30.8, laborCost: 29.6 },
  { date: new Date("2026-11-30"), foodCost: 32.4, laborCost: 28.8 },
  { date: new Date("2026-12-01"), foodCost: 31.8, laborCost: 27.4 },
  { date: new Date("2026-12-02"), foodCost: 30.6, laborCost: 26.8 },
  { date: new Date("2026-12-03"), foodCost: 31.2, laborCost: 28.6 },
];

const dishTurnover = [
  { name: "Caesar Salad", turnover: 8.4 },
  { name: "Salmon", turnover: 7.2 },
  { name: "Short Rib", turnover: 6.8 },
  { name: "Risotto", turnover: 5.6 },
  { name: "Burrata", turnover: 4.9 },
  { name: "Tiramisu", turnover: 3.8 },
];

function ChartCard({
  title,
  description,
  children,
}: {
  title: string;
  description: string;
  children: React.ReactNode;
}) {
  return (
    <section className="rounded-xl border border-slate-100 bg-surface p-4 sm:p-5">
      <div className="min-w-0">
        <h2 className="font-display text-base font-semibold tracking-tight text-slate-900">{title}</h2>
        <p className="mt-1 text-xs text-slate-500">{description}</p>
      </div>
      {children}
    </section>
  );
}

export default function CostPage() {
  return (
    <div className="space-y-5">
      <PageHeader title="Cost" />

      <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
        {costFigures.map((figure) => (
          <article key={figure.label} className="rounded-xl border border-slate-100 bg-surface p-4">
            <div className="flex items-start justify-between gap-2">
              <ChartStatFlow
                formatOptions={{ maximumFractionDigits: figure.value % 1 === 0 ? 0 : 1 }}
                label={figure.label}
                prefix={figure.prefix}
                suffix={figure.suffix}
                value={figure.value}
                valueClassName="text-xl font-semibold text-slate-900"
                labelClassName="text-[11px] text-slate-500"
              />
              <span
                className={`inline-flex shrink-0 items-center gap-1 rounded px-1.5 py-0.5 text-[10px] font-bold ${
                  figure.change >= 0 ? "bg-emerald-50 text-emerald-700" : "bg-rose-50 text-rose-700"
                }`}
              >
                {figure.change >= 0 ? <ArrowUpRight className="size-3" /> : <ArrowDownRight className="size-3" />}
                {Math.abs(figure.change)}%
              </span>
            </div>
            <p className="mt-3 text-[11px] text-slate-400">{figure.detail}</p>
          </article>
        ))}
      </div>

      <div className="grid gap-4 xl:grid-cols-2">
        <ChartCard title="Margin by product" description="Menu-average margin after live ingredient pricing and recipe yields.">
          <BarChart
            aspectRatio="16 / 8"
            className="mt-4"
            data={productMargins}
            margin={{ top: 24, right: 24, bottom: 24, left: 24 }}
          >
            <Bar
              dataKey="margin"
              fill="var(--chart-1)"
              lineCap="round"
              showValue
              valueLabelFormatter={(value) => `${value}%`}
            />
            <BarXAxis />
            <BarYAxis />
            <ChartTooltip />
          </BarChart>
        </ChartCard>

        <ChartCard title="Cost trend" description="Food and labor cost as a share of sales over the last seven days.">
          <LineChart
            aspectRatio="16 / 8"
            className="mt-4"
            data={costTrend}
            margin={{ top: 24, right: 24, bottom: 24, left: 24 }}
          >
            <Grid horizontal vertical={false} />
            <Line dataKey="foodCost" showMarkers stroke="var(--chart-1)" strokeWidth={3} />
            <Line dataKey="laborCost" showMarkers stroke="var(--chart-2)" strokeWidth={3} />
            <ChartTooltip />
          </LineChart>
        </ChartCard>

        <ChartCard title="Dish turnover" description="Completed menu turns per service period, normalized for prep batches.">
          <BarChart
            aspectRatio="16 / 8"
            className="mt-4"
            data={dishTurnover}
            orientation="horizontal"
            margin={{ top: 24, right: 24, bottom: 24, left: 24 }}
          >
            <Bar
              dataKey="turnover"
              fill="var(--chart-3)"
              lineCap="round"
              showValue
              valueLabelFormatter={(value) => `${value.toFixed(1)}×`}
            />
            <BarXAxis />
            <BarYAxis />
            <ChartTooltip />
          </BarChart>
        </ChartCard>

        <ChartCard title="Cost pressure" description="Combined food and labor pressure, smoothed against the 30% + 28% target.">
          <AreaChart
            aspectRatio="16 / 8"
            className="mt-4"
            data={costTrend}
            margin={{ top: 24, right: 24, bottom: 24, left: 24 }}
          >
            <Grid horizontal vertical={false} />
            <Area
              dataKey="foodCost"
              fill="var(--chart-1)"
              fillOpacity={0.5}
              gradientToOpacity={0.2}
              strokeWidth={3}
            />
            <Area
              dataKey="laborCost"
              fill="var(--chart-2)"
              fillOpacity={0.4}
              gradientToOpacity={0.16}
              strokeWidth={3}
            />
            <ChartTooltip />
          </AreaChart>
        </ChartCard>
      </div>
    </div>
  );
}
