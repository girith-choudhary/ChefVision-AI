"use client";

import { useState } from "react";
import { RefreshCw, UploadCloud } from "lucide-react";
import {
  AccountingButton,
  AccountingHeader,
  Field,
  MetricTile,
  money,
  Panel,
  Progress,
  StatusChip,
  Tabs,
} from "./AccountingWorkspace";
import { laborDays, laborImports } from "./data";

type LaborPeriod = "week" | "day";

export default function LaborPage() {
  const [period, setPeriod] = useState<LaborPeriod>("week");
  const [selectedDay, setSelectedDay] = useState(laborDays[4].day);

  const totalHours = laborDays.reduce((total, day) => total + day.hours, 0);
  const overtime = laborDays.reduce((total, day) => total + day.overtime, 0);
  const laborCost = laborDays.reduce((total, day) => total + day.laborCost, 0);
  const sales = laborDays.reduce((total, day) => total + day.sales, 0);
  const foodCost = laborDays.reduce((total, day) => total + day.foodCost, 0);
  const laborPercent = (laborCost / sales) * 100;
  const foodPercent = (foodCost / sales) * 100;
  const primePercent = laborPercent + foodPercent;
  const daily = laborDays.find((day) => day.day === selectedDay) ?? laborDays[0];

  const periodMetrics =
    period === "week"
      ? { hours: totalHours, overtime, cost: laborCost, sales, foodCost, day: null }
      : {
          hours: daily.hours,
          overtime: daily.overtime,
          cost: daily.laborCost,
          sales: daily.sales,
          foodCost: daily.foodCost,
          day: daily.day,
        };

  const laborShare = (periodMetrics.cost / periodMetrics.sales) * 100;
  const foodShare = (periodMetrics.foodCost / periodMetrics.sales) * 100;

  return (
    <div className="space-y-4">
      <AccountingHeader
        title="Labor"
        action={
          <>
            <AccountingButton><UploadCloud className="size-3.5" />Import</AccountingButton>
            <AccountingButton variant="primary"><RefreshCw className="size-3.5" />Sync systems</AccountingButton>
          </>
        }
      />

      <Tabs
        items={[
          { id: "week", label: "Week" },
          { id: "day", label: selectedDay },
        ]}
        value={period}
        onChange={setPeriod}
      />

      <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
        <MetricTile label="Hours" value={`${periodMetrics.hours.toLocaleString()}`} detail={`${periodMetrics.overtime} overtime`} tone={periodMetrics.overtime > 0 ? "amber" : "emerald"} />
        <MetricTile label="Labor cost" value={money(periodMetrics.cost)} detail={`${laborShare.toFixed(1)}% of sales`} tone={laborShare > 30 ? "rose" : "emerald"} />
        <MetricTile label="Food cost" value={money(periodMetrics.foodCost)} detail={`${foodShare.toFixed(1)}% of sales`} tone={foodShare > 31 ? "rose" : "emerald"} />
        <MetricTile label="Prime cost" value={`${(laborShare + foodShare).toFixed(1)}%`} detail={periodMetrics.day ? `${periodMetrics.day} · sales ${money(periodMetrics.sales)}` : `Sales ${money(periodMetrics.sales)}`} tone={laborShare + foodShare > 60 ? "rose" : "emerald"} />
      </div>

      <div className="grid gap-3 xl:grid-cols-[1.2fr_1fr]">
        <Panel title="Labor cost summaries" contentClassName="overflow-x-auto">
          <table className="w-full min-w-[780px] table-fixed text-sm">
            <thead className="bg-slate-50 text-left text-xs text-slate-500">
              <tr>
                <th className="border-b border-slate-100 py-3 pl-4 pr-3 font-medium">Day</th>
                <th className="border-b border-slate-100 py-3 pr-3 text-right font-medium">Hours</th>
                <th className="border-b border-slate-100 py-3 pr-3 text-right font-medium">Overtime</th>
                <th className="border-b border-slate-100 py-3 pr-3 text-right font-medium">Labor</th>
                <th className="border-b border-slate-100 py-3 pr-3 text-right font-medium">Sales</th>
                <th className="border-b border-slate-100 py-3 pr-4 font-medium">Labor %</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {laborDays.map((day) => {
                const share = (day.laborCost / day.sales) * 100;
                return (
                  <tr key={day.day} onClick={() => { setSelectedDay(day.day); setPeriod("day"); }} className={selectedDay === day.day ? "cursor-pointer bg-slate-50" : "cursor-pointer transition-colors hover:bg-slate-50"}>
                    <td className="py-2.5 pl-4 pr-3 font-medium text-slate-900">{day.day}</td>
                    <td className="py-2.5 pr-3 text-right tabular-nums">{day.hours}</td>
                    <td className={`py-2.5 pr-3 text-right tabular-nums ${day.overtime > 0 ? "text-amber-600" : "text-slate-500"}`}>{day.overtime}</td>
                    <td className="py-2.5 pr-3 text-right tabular-nums">{money(day.laborCost)}</td>
                    <td className="py-2.5 pr-3 text-right tabular-nums">{money(day.sales)}</td>
                    <td className="w-36 py-2.5 pr-4">
                      <Progress value={share} tone={share > 30 ? "rose" : "emerald"} />
                      <p className="mt-1 text-[11px] tabular-nums text-slate-500">{share.toFixed(1)}%</p>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </Panel>

        <div className="grid gap-3">
          <Panel title="Labor data imports" contentClassName="divide-y divide-slate-100">
            {laborImports.map((system) => (
              <div key={system.system} className="flex items-center justify-between gap-3 p-4">
                <div className="min-w-0">
                  <p className="text-sm font-medium text-slate-900">{system.system}</p>
                  <p className="text-[11px] text-slate-500">{system.lastImport} · {system.records} records</p>
                </div>
                <StatusChip label={system.status} />
              </div>
            ))}
          </Panel>

          <Panel title="Prime cost" contentClassName="space-y-3 p-4">
            <div>
              <div className="flex justify-between text-sm"><span className="text-slate-600">Food</span><span className="tabular-nums">{foodShare.toFixed(1)}%</span></div>
              <div className="mt-1.5"><Progress value={foodShare} tone={foodShare > 31 ? "rose" : "emerald"} /></div>
            </div>
            <div>
              <div className="flex justify-between text-sm"><span className="text-slate-600">Labor</span><span className="tabular-nums">{laborShare.toFixed(1)}%</span></div>
              <div className="mt-1.5"><Progress value={laborShare} tone={laborShare > 30 ? "rose" : "emerald"} /></div>
            </div>
            <div className="grid grid-cols-3 gap-3">
              <Field label="Food" value={money(periodMetrics.foodCost)} />
              <Field label="Labor" value={money(periodMetrics.cost)} />
              <Field label="Prime" value={money(periodMetrics.foodCost + periodMetrics.cost)} />
            </div>
          </Panel>
        </div>
      </div>
    </div>
  );
}
