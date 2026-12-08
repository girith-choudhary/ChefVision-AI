"use client";

import { useState } from "react";
import { ArrowDownRight, ArrowUpRight, Sparkles } from "lucide-react";
import { Area, AreaChart } from "@/components/charts/area-chart";
import { ChartTooltip } from "@/components/charts/tooltip/chart-tooltip";
import { ChartStatFlow } from "@/components/charts/chart-stat-flow";
import { Grid } from "@/components/charts/grid";
import { Line, LineChart } from "@/components/charts/line-chart";
import Bar from "@/components/charts/bar";
import BarChart from "@/components/charts/bar-chart";
import { BarXAxis } from "@/components/charts/bar-x-axis";
import { PageHeader, StatusBadge, type Tone } from "../../shared/ui";
import {
  aiPrompts,
  aiQuickAnswers,
  categoryBudgets,
  costExceptions,
  dailyPnl,
  dataFeeds,
  demandForecast,
  dishFilters,
  dishPerformance,
  forecastFigures,
  inventoryValue,
  operationalIssues,
  outletPerformance,
  reportActions,
  scopes,
  stockVariances,
  type ForecastView,
} from "./data";

function Panel({
  title,
  action,
  children,
  className = "",
}: {
  title: string;
  action?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <section className={`min-w-0 rounded-xl border border-slate-100 bg-surface p-4 ${className}`}>
      <div className="flex items-center justify-between gap-3">
        <h2 className="min-w-0 font-display text-base font-semibold tracking-tight text-slate-900">{title}</h2>
        {action}
      </div>
      <div className="mt-4">{children}</div>
    </section>
  );
}

function MetricCard({ figure }: { figure: (typeof forecastFigures)[number] }) {
  const positive = figure.goodWhenDown ? figure.change <= 0 : figure.change >= 0;

  return (
    <article className="min-w-0 rounded-xl border border-slate-100 bg-surface p-3">
      <div className="flex min-w-0 items-start justify-between gap-2">
        <ChartStatFlow
          formatOptions={{ maximumFractionDigits: figure.value % 1 === 0 ? 0 : 1 }}
          label={figure.label}
          prefix={figure.prefix}
          suffix={figure.suffix}
          value={figure.value}
          valueClassName="text-lg font-semibold text-slate-900"
          labelClassName="text-[11px] text-slate-500"
        />
        <span
          className={`inline-flex shrink-0 items-center gap-1 rounded px-1.5 py-0.5 text-[10px] font-semibold ${
            positive ? "bg-emerald-50 text-emerald-700" : "bg-rose-50 text-rose-700"
          }`}
        >
          {figure.change >= 0 ? <ArrowUpRight className="size-3" /> : <ArrowDownRight className="size-3" />}
          {Math.abs(figure.change)}%
        </span>
      </div>
      <p className="mt-2 truncate text-[11px] text-slate-400">{figure.detail}</p>
    </article>
  );
}

function Segmented<T extends string>({
  options,
  value,
  onChange,
  compact = false,
}: {
  options: readonly T[];
  value: T;
  onChange: (value: T) => void;
  compact?: boolean;
}) {
  return (
    <div className="inline-flex rounded-lg border border-slate-200 bg-white p-0.5">
      {options.map((option) => (
        <button
          key={option}
          type="button"
          onClick={() => onChange(option)}
          className={`rounded-md font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-slate-900 ${
            compact ? "px-2 py-1 text-[11px]" : "px-3 py-1.5 text-xs"
          } ${option === value ? "bg-slate-900 text-white" : "text-slate-600 hover:text-slate-900"}`}
        >
          {option}
        </button>
      ))}
    </div>
  );
}

function issueTone(issue: string): Tone {
  if (issue === "Leakage" || issue === "Waste") return "rose";
  if (issue === "Count") return "amber";
  return "sky";
}

function feedTone(status: string): Tone {
  if (status === "Connected" || status === "Imported") return "emerald";
  if (status === "Action") return "amber";
  return "slate";
}

export default function FinancialReportsPage() {
  const [view, setView] = useState<ForecastView>("floor");
  const [scope, setScope] = useState("Company");
  const [dishFilter, setDishFilter] = useState("All");
  const [question, setQuestion] = useState("");
  const [aiAnswer, setAiAnswer] = useState<string | null>(null);

  const scopedVariances = scope === "Company"
    ? stockVariances
    : stockVariances.filter((item) => item.location === scope);
  const scopedOutlets = scope === "Company"
    ? outletPerformance
    : outletPerformance.filter((outlet) => outlet.outlet === scope);
  const scopedIssues = scope === "Company"
    ? operationalIssues
    : operationalIssues.filter((issue) => issue.locations.includes(scope));
  const filteredDishes = dishFilter === "All"
    ? dishPerformance
    : dishPerformance.filter((dish) => dish.classification === dishFilter);

  return (
    <div className="space-y-4">
      <PageHeader
        title="Forecasting"
        action={
          <div className="flex flex-wrap items-center gap-2">
            <Segmented options={["floor", "office"] as const} value={view} onChange={setView} />
            <Segmented options={scopes} value={scope} onChange={setScope} compact />
          </div>
        }
      />

      <div className="grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-7">
        {forecastFigures.map((figure) => (
          <MetricCard figure={figure} key={figure.id} />
        ))}
      </div>

      {view === "floor" ? (
        <div className="grid gap-4 xl:grid-cols-12">
          <Panel title="Exceptions" className="xl:col-span-8">
            <div className="-mx-4 overflow-x-auto px-4">
              <table className="w-full min-w-[720px] text-left text-xs">
                <thead className="text-[11px] text-slate-500">
                  <tr className="border-b border-slate-100">
                    <th className="pb-2 font-medium">Item</th>
                    <th className="pb-2 font-medium">Issue</th>
                    <th className="pb-2 font-medium">Actual / theory</th>
                    <th className="pb-2 font-medium">Purchased</th>
                    <th className="pb-2 font-medium">Open / close</th>
                    <th className="pb-2 font-medium">Variance</th>
                    <th className="pb-2 font-medium">Remaining</th>
                    <th className="pb-2 font-medium">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-50">
                  {scopedVariances.map((item) => (
                    <tr key={item.id} className="text-slate-700">
                      <td className="py-3">
                        <div className="font-medium text-slate-900">{item.item}</div>
                        <div className="text-[11px] text-slate-400">{item.location}</div>
                      </td>
                      <td className="py-3"><StatusBadge label={item.issue} tone={issueTone(item.issue)} /></td>
                      <td className="py-3 tabular-nums">{item.usedActual} / {item.usedTheoretical}</td>
                      <td className="py-3 tabular-nums">${item.purchased.toLocaleString()}</td>
                      <td className="py-3 tabular-nums">${item.openingValue.toLocaleString()} / ${item.closingValue.toLocaleString()}</td>
                      <td className={`py-3 font-semibold tabular-nums ${item.variancePercent > 10 ? "text-rose-600" : "text-slate-900"}`}>
                        {item.variancePercent}%
                      </td>
                      <td className="py-3 tabular-nums">{item.remaining}</td>
                      <td className="py-3">
                        <StatusBadge label={item.correctiveClosed ? "Closed" : "Open"} tone={item.correctiveClosed ? "emerald" : "rose"} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>

          <div className="space-y-4 xl:col-span-4">
            <Panel title="Price alerts">
              <ul className="space-y-3">
                {costExceptions.map((item) => (
                  <li key={item.id} className="rounded-lg bg-slate-50 p-3">
                    <div className="flex items-center justify-between gap-2">
                      <span className="min-w-0 truncate font-medium text-slate-900">{item.item}</span>
                      <span className={`text-xs font-semibold tabular-nums ${item.priceChange >= 0 ? "text-rose-600" : "text-emerald-600"}`}>
                        {item.priceChange > 0 ? "+" : ""}{item.priceChange}%
                      </span>
                    </div>
                    <p className="mt-1 text-[11px] text-slate-500">{item.action}</p>
                  </li>
                ))}
              </ul>
            </Panel>

            <Panel title="Demand">
              <div className="grid grid-cols-4 gap-2">
                {demandForecast.slice(0, 4).map((day) => (
                  <div key={day.date.toISOString()} className="rounded-lg border border-slate-100 p-2 text-center">
                    <p className="text-[11px] text-slate-500">{day.day}</p>
                    <p className="text-sm font-semibold tabular-nums text-slate-900">{day.covers}</p>
                    <p className="text-[10px] text-slate-400">{day.events} events</p>
                  </div>
                ))}
              </div>
            </Panel>
          </div>

          <Panel title="Repeat issues" className="xl:col-span-7">
            <div className="-mx-4 overflow-x-auto px-4">
              <table className="w-full min-w-[640px] text-left text-xs">
                <thead className="text-[11px] text-slate-500">
                  <tr className="border-b border-slate-100">
                    <th className="pb-2 font-medium">Issue</th>
                    <th className="pb-2 font-medium">Locations</th>
                    <th className="pb-2 font-medium">Count</th>
                    <th className="pb-2 font-medium">Closed</th>
                    <th className="pb-2 font-medium">Owner</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-50">
                  {scopedIssues.map((issue) => (
                    <tr key={issue.id} className="text-slate-700">
                      <td className="py-3 font-medium text-slate-900">{issue.issue}</td>
                      <td className="py-3">{issue.locations}</td>
                      <td className="py-3 tabular-nums">{issue.occurrences}</td>
                      <td className="py-3 tabular-nums">{issue.closed} / {issue.occurrences}</td>
                      <td className="py-3">{issue.owner}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>

          <Panel title="Ask operations" className="xl:col-span-5">
            <form
              onSubmit={(event) => {
                event.preventDefault();
                setAiAnswer(question.trim() ? aiQuickAnswers[0] : null);
              }}
              className="flex gap-2"
            >
              <input
                value={question}
                onChange={(event) => setQuestion(event.target.value)}
                placeholder="Ask costs or performance"
                className="min-w-0 flex-1 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 outline-none focus:border-slate-900 focus-visible:ring-2 focus-visible:ring-slate-900"
              />
              <button
                type="submit"
                className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-2 text-xs font-semibold text-white transition-colors hover:bg-slate-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-slate-900"
              >
                <Sparkles className="size-3.5" />
                Ask
              </button>
            </form>
            <div className="mt-3 flex flex-wrap gap-2">
              {aiPrompts.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  onClick={() => setQuestion(prompt)}
                  className="rounded-full bg-slate-100 px-2.5 py-1 text-[11px] font-medium text-slate-600 transition-colors hover:text-slate-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-slate-900"
                >
                  {prompt}
                </button>
              ))}
            </div>
            {aiAnswer ? <p className="mt-3 rounded-lg bg-emerald-50 p-3 text-xs text-emerald-800">{aiAnswer}</p> : null}
          </Panel>
        </div>
      ) : (
        <div className="space-y-4">
          <div className="grid gap-4 xl:grid-cols-12">
            <Panel title="Revenue and covers" className="xl:col-span-7">
              <AreaChart aspectRatio="16 / 7" data={demandForecast} margin={{ top: 24, right: 24, bottom: 24, left: 24 }}>
                <Grid horizontal vertical={false} />
                <Area dataKey="revenue" fill="var(--chart-1)" fillOpacity={0.6} gradientToOpacity={0.2} strokeWidth={3} />
                <Area dataKey="covers" fill="var(--chart-3)" fillOpacity={0.4} gradientToOpacity={0.15} strokeWidth={3} />
                <ChartTooltip />
              </AreaChart>
            </Panel>

            <Panel title="Labor trajectory" className="xl:col-span-5">
              <LineChart aspectRatio="16 / 7" data={demandForecast} margin={{ top: 24, right: 24, bottom: 24, left: 24 }}>
                <Grid horizontal vertical={false} />
                <Line dataKey="laborPercent" showMarkers stroke="var(--chart-2)" strokeWidth={3} />
                <ChartTooltip />
              </LineChart>
            </Panel>
          </div>

          <div className="grid gap-4 xl:grid-cols-12">
            <Panel title="Daily P&L" className="xl:col-span-7">
              <div className="-mx-4 overflow-x-auto px-4">
                <table className="w-full min-w-[680px] text-left text-xs">
                  <thead className="text-[11px] text-slate-500">
                    <tr className="border-b border-slate-100">
                      <th className="pb-2 font-medium">Day</th>
                      <th className="pb-2 font-medium">Sales</th>
                      <th className="pb-2 font-medium">P&L</th>
                      <th className="pb-2 font-medium">Food</th>
                      <th className="pb-2 font-medium">Labor</th>
                      <th className="pb-2 font-medium">Prime</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-50">
                    {dailyPnl.map((day) => (
                      <tr key={day.date} className="text-slate-700">
                        <td className="py-3 font-medium text-slate-900">{day.date}</td>
                        <td className="py-3 tabular-nums">${day.sales.toLocaleString()}</td>
                        <td className="py-3 font-semibold tabular-nums text-emerald-600">${day.controllablePnl.toLocaleString()}</td>
                        <td className="py-3 tabular-nums">{day.foodCost}%</td>
                        <td className="py-3 tabular-nums">{day.laborCost}%</td>
                        <td className="py-3 tabular-nums">{day.primeCost}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="mt-3 flex flex-wrap gap-2 text-[11px] font-medium text-slate-600">
                <span className="rounded bg-slate-100 px-2 py-1">Week over week +8.4%</span>
                <span className="rounded bg-slate-100 px-2 py-1">Year over year +12.6%</span>
              </div>
            </Panel>

            <Panel title="Inventory value" className="xl:col-span-5">
              <AreaChart aspectRatio="16 / 7" data={inventoryValue} margin={{ top: 24, right: 24, bottom: 24, left: 24 }}>
                <Grid horizontal vertical={false} />
                <Area dataKey="opening" fill="var(--chart-2)" fillOpacity={0.4} gradientToOpacity={0.15} strokeWidth={3} />
                <Area dataKey="closing" fill="var(--chart-3)" fillOpacity={0.4} gradientToOpacity={0.15} strokeWidth={3} />
                <ChartTooltip />
              </AreaChart>
            </Panel>
          </div>

          <div className="grid gap-4 xl:grid-cols-12">
            <Panel
              title="Menu performance"
              className="xl:col-span-7"
              action={<Segmented options={dishFilters} value={dishFilter} onChange={setDishFilter} compact />}
            >
              <div className="-mx-4 overflow-x-auto px-4">
                <table className="w-full min-w-[620px] text-left text-xs">
                  <thead className="text-[11px] text-slate-500">
                    <tr className="border-b border-slate-100">
                      <th className="pb-2 font-medium">Dish</th>
                      <th className="pb-2 font-medium">Mix</th>
                      <th className="pb-2 font-medium">Contribution</th>
                      <th className="pb-2 font-medium">Margin</th>
                      <th className="pb-2 font-medium">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-50">
                    {filteredDishes.map((dish) => (
                      <tr key={dish.id} className="text-slate-700">
                        <td className="py-3">
                          <div className="font-medium text-slate-900">{dish.dish}</div>
                          <div className="text-[11px] text-slate-400">{dish.classification}</div>
                        </td>
                        <td className="py-3 tabular-nums">{dish.mix}%</td>
                        <td className="py-3 tabular-nums">${dish.contribution}</td>
                        <td className="py-3 tabular-nums">{dish.margin}%</td>
                        <td className="py-3">{dish.recommendation}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Panel>

            <Panel title="Contribution margin" className="xl:col-span-5">
              <BarChart
                aspectRatio="16 / 7"
                data={dishPerformance}
                xDataKey="dish"
                margin={{ top: 24, right: 24, bottom: 24, left: 24 }}
              >
                <Bar dataKey="contribution" fill="var(--chart-1)" lineCap="round" showValue valueLabelFormatter={(value) => `$${value}`} />
                <BarXAxis />
                <ChartTooltip />
              </BarChart>
            </Panel>
          </div>

          <div className="grid gap-4 xl:grid-cols-12">
            <Panel title="Outlet health" className="xl:col-span-7">
              <div className="-mx-4 overflow-x-auto px-4">
                <table className="w-full min-w-[680px] text-left text-xs">
                  <thead className="text-[11px] text-slate-500">
                    <tr className="border-b border-slate-100">
                      <th className="pb-2 font-medium">Outlet</th>
                      <th className="pb-2 font-medium">Health</th>
                      <th className="pb-2 font-medium">Variance</th>
                      <th className="pb-2 font-medium">Food</th>
                      <th className="pb-2 font-medium">Labor</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-50">
                    {scopedOutlets.map((outlet) => (
                      <tr key={outlet.outlet} className="text-slate-700">
                        <td className="py-3 font-medium text-slate-900">
                          {outlet.outlet}
                          <span className="ml-2 text-[11px] text-slate-400">{outlet.region}</span>
                        </td>
                        <td className="py-3 font-semibold tabular-nums text-emerald-600">{outlet.health}</td>
                        <td className="py-3 tabular-nums">{outlet.variance}%</td>
                        <td className="py-3 tabular-nums">{outlet.foodCost}%</td>
                        <td className="py-3 tabular-nums">{outlet.laborCost}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Panel>

            <Panel title="Category spend" className="xl:col-span-5">
              <ul className="space-y-3">
                {categoryBudgets.map((budget) => (
                  <li key={budget.id}>
                    <div className="flex items-center justify-between gap-2 text-xs">
                      <span className="font-medium text-slate-900">{budget.category}</span>
                      <span className={`font-semibold tabular-nums ${budget.coverage > 100 ? "text-rose-600" : "text-slate-600"}`}>
                        {budget.coverage}%
                      </span>
                    </div>
                    <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-slate-100">
                      <div className={`h-full rounded-full ${budget.coverage > 100 ? "bg-rose-500" : "bg-emerald-500"}`} style={{ width: `${Math.min(budget.coverage, 100)}%` }} />
                    </div>
                  </li>
                ))}
              </ul>
            </Panel>
          </div>

          <div className="grid gap-4 xl:grid-cols-12">
            <Panel title="Reports" className="xl:col-span-5">
              <div className="flex flex-wrap gap-2">
                {reportActions.map((report) => (
                  <button
                    key={report.id}
                    type="button"
                    className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 transition-colors hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-slate-900"
                  >
                    {report.label}
                  </button>
                ))}
              </div>
              <p className="mt-3 text-[11px] text-slate-500">Regional and company-wide scope</p>
            </Panel>

            <Panel title="Data feeds" className="xl:col-span-7">
              <div className="-mx-4 overflow-x-auto px-4">
                <table className="w-full min-w-[620px] text-left text-xs">
                  <thead className="text-[11px] text-slate-500">
                    <tr className="border-b border-slate-100">
                      <th className="pb-2 font-medium">Source</th>
                      <th className="pb-2 font-medium">Status</th>
                      <th className="pb-2 font-medium">Cadence</th>
                      <th className="pb-2 font-medium">Coverage</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-50">
                    {dataFeeds.map((feed) => (
                      <tr key={feed.id} className="text-slate-700">
                        <td className="py-3 font-medium text-slate-900">{feed.source}</td>
                        <td className="py-3"><StatusBadge label={feed.status} tone={feedTone(feed.status)} /></td>
                        <td className="py-3">{feed.cadence}</td>
                        <td className="py-3 tabular-nums">{feed.coverage}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Panel>
          </div>
        </div>
      )}
    </div>
  );
}
