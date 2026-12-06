"use client";

import { useMemo, useState } from "react";
import { ArrowDownRight, ArrowUpRight, Thermometer, Wrench } from "lucide-react";
import { PageHeader, StatusBadge, type Tone } from "../../shared/ui";
import { FilterGroup, Metric, Panel } from "./controls";
import {
  equipmentAssets,
  inventoryOutlets,
  maintenanceTasks,
  money,
  serviceRecords,
  temperatureSensors,
  workOrders,
} from "./data";

const assetStatuses = ["All status", "Running", "Attention", "Down", "Service due"];

const assetTone: Record<EquipmentStatus, Tone> = {
  Running: "emerald",
  Attention: "amber",
  Down: "rose",
  "Service due": "indigo",
};

const workTone: Record<string, Tone> = {
  Open: "amber",
  "In repair": "sky",
  Escalated: "rose",
  Closed: "emerald",
};

const taskTone: Record<string, Tone> = {
  Overdue: "rose",
  Today: "amber",
  Scheduled: "indigo",
};

type EquipmentStatus = (typeof equipmentAssets)[number]["status"];

export default function EquipmentPage() {
  const [outlet, setOutlet] = useState("All outlets");
  const [status, setStatus] = useState("All status");

  const assets = useMemo(
    () => equipmentAssets.filter((asset) => (outlet === "All outlets" || asset.outlet === outlet) && (status === "All status" || asset.status === status)),
    [outlet, status]
  );

  const down = equipmentAssets.filter((asset) => asset.status === "Down").length;
  const openWork = workOrders.filter((order) => order.status !== "Closed").length;
  const dueMaintenance = maintenanceTasks.filter((task) => task.status !== "Scheduled").length;
  const repairCost = serviceRecords.reduce((sum, record) => sum + record.cost, 0);

  return (
    <div className="space-y-5">
      <PageHeader title="Equipment" />

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Metric label="Assets" value={String(equipmentAssets.length)} detail={`${assets.length} filtered`} />
        <Metric label="Down" value={String(down)} detail="Immediate repair" tone={down ? "rose" : "emerald"} />
        <Metric label="Work orders" value={String(openWork)} detail="Open or escalated" tone={openWork ? "amber" : "emerald"} />
        <Metric label="Service spend" value={money(repairCost)} detail="Recorded repairs" tone="sky" />
      </div>

      <Panel title="Controls">
        <div className="flex flex-wrap items-center gap-2">
          <FilterGroup label="Outlet" options={["All outlets", ...inventoryOutlets]} value={outlet} onChange={setOutlet} />
          <FilterGroup label="Status" options={assetStatuses} value={status} onChange={setStatus} />
        </div>
      </Panel>

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_360px]">
        <Panel title="Asset register">
          <div className="-mx-4 overflow-x-auto px-4">
            <table className="w-full min-w-[840px] text-left text-[12px]">
              <thead className="text-slate-500">
                <tr className="border-b border-slate-100">
                  <th className="pb-2 pr-3 font-medium">Asset</th>
                  <th className="pb-2 pr-3 font-medium">Outlet / location</th>
                  <th className="pb-2 pr-3 font-medium">Status</th>
                  <th className="pb-2 pr-3 text-right font-medium">Faults</th>
                  <th className="pb-2 pr-3 font-medium">Warranty / contract</th>
                  <th className="pb-2 font-medium">Decision</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {assets.map((asset) => (
                  <tr key={asset.id}>
                    <td className="py-2.5 pr-3">
                      <div className="font-semibold text-slate-900">{asset.name}</div>
                      <div className="text-[11px] text-slate-500">{asset.category} · installed {asset.installed}</div>
                    </td>
                    <td className="py-2.5 pr-3 text-slate-600">{asset.outlet} · {asset.location}</td>
                    <td className="py-2.5 pr-3"><StatusBadge label={asset.status} tone={assetTone[asset.status]} /></td>
                    <td className="py-2.5 pr-3 text-right font-semibold tabular-nums text-slate-900">{asset.repeatFaults}</td>
                    <td className="py-2.5 pr-3 text-[11px] text-slate-600">{asset.warranty} · {asset.contract}</td>
                    <td className="py-2.5">
                      <span className={`text-[11px] font-semibold ${asset.decision === "Replace candidate" ? "text-rose-600" : "text-slate-600"}`}>{asset.decision}</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>

        <div className="grid min-w-0 gap-4">
          <Panel title="Temperature logs">
            <ul className="space-y-3">
              {temperatureSensors.map((sensor) => {
                const alert = sensor.status === "Alert" || sensor.status === "Offline" || sensor.reading > sensor.max || sensor.reading < sensor.min;
                const span = sensor.max - sensor.min;
                const position = span > 0 ? Math.max(0, Math.min(100, ((sensor.reading - sensor.min) / span) * 100)) : 50;
                return (
                  <li key={sensor.id} className="rounded-lg border border-slate-100 p-3">
                    <div className="flex min-w-0 items-center justify-between gap-2">
                      <div className="flex min-w-0 items-center gap-2">
                        <Thermometer className={`h-3.5 w-3.5 shrink-0 ${alert ? "text-rose-500" : "text-emerald-500"}`} />
                        <span className="truncate text-xs font-semibold text-slate-900">{sensor.asset}</span>
                      </div>
                      <StatusBadge label={sensor.status} tone={alert ? "rose" : "emerald"} />
                    </div>
                    <div className="mt-2 flex items-center justify-between text-[11px] font-medium text-slate-500">
                      <span>{sensor.location}</span>
                      <span className="tabular-nums text-slate-900">{sensor.status === "Offline" ? "—" : `${sensor.reading}${sensor.unit}`}</span>
                    </div>
                    {span > 0 ? (
                      <div aria-label={`${sensor.asset} temperature range`} className="mt-2 h-1.5 overflow-hidden rounded-full bg-slate-100">
                        <div className={`h-full rounded-full ${alert ? "bg-rose-500" : "bg-emerald-500"}`} style={{ marginLeft: `${position}%`, width: "8%" }} />
                      </div>
                    ) : null}
                    {sensor.trend !== 0 ? (
                      <div className={`mt-2 inline-flex items-center gap-1 text-[10px] font-semibold ${sensor.trend > 0 ? "text-rose-600" : "text-emerald-600"}`}>
                        {sensor.trend > 0 ? <ArrowUpRight className="h-3 w-3" /> : <ArrowDownRight className="h-3 w-3" />}
                        {Math.abs(sensor.trend)}{sensor.unit}
                      </div>
                    ) : null}
                  </li>
                );
              })}
            </ul>
          </Panel>

          <Panel title="Maintenance">
            <ul className="space-y-2">
              {maintenanceTasks.map((task) => (
                <li key={task.id} className="flex min-w-0 items-center justify-between gap-3">
                  <div className="min-w-0">
                    <div className="truncate text-xs font-semibold text-slate-900">{task.task}</div>
                    <div className="truncate text-[11px] text-slate-500">{task.asset} · {task.frequency} · {task.due}</div>
                  </div>
                  <StatusBadge label={task.status} tone={taskTone[task.status]} />
                </li>
              ))}
            </ul>
          </Panel>
        </div>
      </div>

      <div className="grid gap-4 xl:grid-cols-2">
        <Panel title="Work orders" action={<Wrench className="h-4 w-4 shrink-0 text-slate-400" />}>
          <ul className="space-y-2">
            {workOrders.map((order) => (
              <li key={order.id} className="flex min-w-0 items-center justify-between gap-3 rounded-lg bg-slate-50 px-3 py-2">
                <div className="min-w-0">
                  <div className="truncate text-xs font-semibold text-slate-900">{order.issue}</div>
                  <div className="truncate text-[11px] text-slate-500">{order.asset} · {order.owner} · due {order.due} · {order.priority}</div>
                </div>
                <StatusBadge label={order.status} tone={workTone[order.status]} />
              </li>
            ))}
          </ul>
        </Panel>

        <Panel title="Service history">
          <div className="-mx-4 overflow-x-auto px-4">
            <table className="w-full min-w-[520px] text-left text-[12px]">
              <thead className="text-slate-500">
                <tr className="border-b border-slate-100">
                  <th className="pb-2 pr-3 font-medium">Asset</th>
                  <th className="pb-2 pr-3 font-medium">Fault / result</th>
                  <th className="pb-2 pr-3 text-right font-medium">Cost</th>
                  <th className="pb-2 text-right font-medium">Downtime</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {serviceRecords.map((record) => (
                  <tr key={record.id}>
                    <td className="py-2.5 pr-3 font-medium text-slate-900">{record.asset}<span className="block text-[11px] text-slate-500">{record.date}</span></td>
                    <td className="py-2.5 pr-3 text-slate-600">{record.fault} · {record.result}</td>
                    <td className="py-2.5 pr-3 text-right font-semibold tabular-nums text-slate-900">{money(record.cost)}</td>
                    <td className="py-2.5 text-right text-slate-600">{record.downtime}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      </div>
    </div>
  );
}
