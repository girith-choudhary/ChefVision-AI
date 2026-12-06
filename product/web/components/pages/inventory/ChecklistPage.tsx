"use client";

import { useState } from "react";
import { Camera, CircleCheck, CircleX, Clock, FileText, TriangleAlert } from "lucide-react";
import { PageHeader, StatusBadge, type Tone } from "../../shared/ui";
import { FilterGroup, Metric, Panel } from "./controls";
import {
  checklistAudits,
  checklistTasks,
  checklistTraining,
  correctiveActions,
  inventoryOutlets,
} from "./data";

const departments = ["All departments", "Kitchen", "Front of house", "Facilities"];
const shifts = ["All shifts", "AM", "PM"];
const frequencies = ["All", "Daily", "Weekly", "Monthly"];

const statusTone: Record<string, Tone> = {
  Complete: "emerald",
  Due: "sky",
  Overdue: "rose",
  Blocked: "amber",
  Scheduled: "indigo",
};

const photoTone: Record<string, Tone> = {
  Submitted: "sky",
  Required: "amber",
  Verified: "emerald",
  Rejected: "rose",
};

export default function ChecklistPage() {
  const [outlet, setOutlet] = useState("All outlets");
  const [department, setDepartment] = useState("All departments");
  const [shift, setShift] = useState("All shifts");
  const [frequency, setFrequency] = useState("All");
  const [results, setResults] = useState<Record<string, boolean>>({});

  const visibleTasks = checklistTasks.filter((task) => {
    const outletMatch = outlet === "All outlets" || task.outlet === outlet;
    const departmentMatch = department === "All departments" || task.department === department;
    const shiftMatch = shift === "All shifts" || task.shift === shift;
    const frequencyMatch = frequency === "All" || task.frequency === frequency;
    return outletMatch && departmentMatch && shiftMatch && frequencyMatch;
  });

  const overdue = checklistTasks.filter((task) => task.status === "Overdue");
  const photoPending = checklistTasks.filter((task) => task.photo === "Required");
  const latestAudit = checklistAudits[0];
  const openActions = correctiveActions.filter((action) => action.status !== "Closed").length;

  const record = (id: string, pass: boolean) => setResults((current) => ({ ...current, [id]: pass }));

  return (
    <div className="space-y-5">
      <PageHeader title="Checklist" />

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Metric label="Due now" value={String(checklistTasks.filter((task) => task.status === "Due").length)} detail="Open checks" tone="sky" />
        <Metric label="Overdue" value={String(overdue.length)} detail="Escalate" tone={overdue.length ? "rose" : "emerald"} />
        <Metric label="Photo pending" value={String(photoPending.length)} detail="AI verification" tone={photoPending.length ? "amber" : "emerald"} />
        <Metric label="Latest audit" value={`${latestAudit.score}%`} detail={`${openActions} open actions`} tone={latestAudit.score >= 90 ? "emerald" : "amber"} />
      </div>

      <Panel title="Controls">
        <div className="flex flex-wrap items-center gap-2">
          <FilterGroup label="Outlet" options={["All outlets", ...inventoryOutlets]} value={outlet} onChange={setOutlet} />
          <FilterGroup label="Department" options={departments} value={department} onChange={setDepartment} />
          <FilterGroup label="Shift" options={shifts} value={shift} onChange={setShift} />
          <FilterGroup label="Frequency" options={frequencies} value={frequency} onChange={setFrequency} />
        </div>
      </Panel>

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_360px]">
        <Panel title="Run checklist">
          <ul className="space-y-3">
            {visibleTasks.map((task) => {
              const result = results[task.id] ?? task.pass;
              const temperatureAlert = task.temperature && (task.temperature.reading > task.temperature.max || task.temperature.reading < task.temperature.min);
              return (
                <li key={task.id} className="rounded-lg border border-slate-100 p-3">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0">
                      <div className="flex min-w-0 flex-wrap items-center gap-2">
                        <h3 className="truncate text-sm font-semibold text-slate-900">{task.title}</h3>
                        <StatusBadge label={task.status} tone={statusTone[task.status]} />
                        {task.escalated ? <StatusBadge label="Escalated" tone="rose" /> : null}
                      </div>
                      <div className="mt-1 flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1 text-[11px] font-medium text-slate-500">
                        <span>{task.list}</span>
                        <span>{task.outlet} · {task.department} · {task.shift}</span>
                        <span>{task.owner}</span>
                        <span className="inline-flex items-center gap-1"><Clock className="h-3 w-3 shrink-0" />{task.due}</span>
                      </div>
                    </div>
                    <div className="flex shrink-0 items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() => record(task.id, true)}
                        aria-pressed={result === true}
                        className={`inline-flex h-8 items-center gap-1 rounded-lg px-2.5 text-[11px] font-semibold outline-none transition-colors hover:bg-slate-50 focus-visible:ring-2 focus-visible:ring-emerald-500/50 ${result === true ? "bg-emerald-50 text-emerald-700" : "border border-slate-200 bg-surface text-slate-600"}`}
                      >
                        <CircleCheck className="h-3.5 w-3.5 shrink-0" />Pass
                      </button>
                      <button
                        type="button"
                        onClick={() => record(task.id, false)}
                        aria-pressed={result === false}
                        className={`inline-flex h-8 items-center gap-1 rounded-lg px-2.5 text-[11px] font-semibold outline-none transition-colors hover:bg-slate-50 focus-visible:ring-2 focus-visible:ring-emerald-500/50 ${result === false ? "bg-rose-50 text-rose-700" : "border border-slate-200 bg-surface text-slate-600"}`}
                      >
                        <CircleX className="h-3.5 w-3.5 shrink-0" />Fail
                      </button>
                    </div>
                  </div>

                  <div className="mt-3 flex flex-wrap items-center gap-2">
                    {task.temperature ? (
                      <span className={`inline-flex items-center gap-1 rounded px-2 py-1 text-[10px] font-semibold ${temperatureAlert ? "bg-rose-50 text-rose-700" : "bg-emerald-50 text-emerald-700"}`}>
                        {task.temperature.reading}{task.temperature.unit} · {task.temperature.min}–{task.temperature.max}{task.temperature.unit}
                      </span>
                    ) : null}
                    {task.photo ? (
                      <span className={`inline-flex items-center gap-1 rounded px-2 py-1 text-[10px] font-semibold ${photoTone[task.photo] === "emerald" ? "bg-emerald-50 text-emerald-700" : photoTone[task.photo] === "rose" ? "bg-rose-50 text-rose-700" : photoTone[task.photo] === "sky" ? "bg-sky-50 text-sky-700" : "bg-amber-50 text-amber-700"}`}>
                        <Camera className="h-3 w-3 shrink-0" />{task.photo}
                      </span>
                    ) : null}
                    {task.aiCheck ? <StatusBadge label={`AI: ${task.aiCheck}`} tone={task.aiCheck === "Match" ? "emerald" : "amber"} /> : null}
                    <span className="inline-flex items-center gap-1 rounded bg-slate-100 px-2 py-1 text-[10px] font-semibold text-slate-600">
                      <FileText className="h-3 w-3 shrink-0" />{task.sop}
                    </span>
                  </div>
                </li>
              );
            })}
          </ul>
        </Panel>

        <div className="grid min-w-0 gap-4">
          <Panel title="Audit history">
            <ul className="space-y-3">
              {checklistAudits.map((audit) => (
                <li key={audit.id} className="rounded-lg border border-slate-100 p-3">
                  <div className="flex items-center justify-between gap-2">
                    <div className="min-w-0 text-xs font-bold text-slate-900">{audit.type} · {audit.outlet}</div>
                    <span className="shrink-0 text-sm font-bold tabular-nums text-slate-900">{audit.score}%</span>
                  </div>
                  <div className="mt-1 flex items-center justify-between text-[11px] font-medium text-slate-500">
                    <span>{audit.date}</span>
                    <span>{audit.failures} fails · {audit.openActions} open</span>
                  </div>
                  <div className="mt-2 inline-flex items-center gap-1 rounded bg-slate-100 px-2 py-1 text-[10px] font-semibold text-slate-600">
                    <TriangleAlert className="h-3 w-3 shrink-0" />{audit.repeatPattern}
                  </div>
                </li>
              ))}
            </ul>
          </Panel>

          <Panel title="Corrective actions">
            <ul className="space-y-2">
              {correctiveActions.map((action) => (
                <li key={action.id} className="flex min-w-0 items-center justify-between gap-3 rounded-lg bg-slate-50 px-3 py-2">
                  <div className="min-w-0">
                    <div className="truncate text-xs font-semibold text-slate-900">{action.issue}</div>
                    <div className="truncate text-[11px] text-slate-500">{action.owner} · {action.due} · {action.evidence}</div>
                  </div>
                  <StatusBadge label={action.status} tone={action.status === "Closed" ? "emerald" : action.status === "Escalated" ? "rose" : "amber"} />
                </li>
              ))}
            </ul>
          </Panel>

          <Panel title="Training">
            <div className="flex flex-wrap gap-2">
              {checklistTraining.map((item) => (
                <span key={item} className="rounded-full bg-slate-100 px-2.5 py-1.5 text-[11px] font-semibold text-slate-700">{item}</span>
              ))}
            </div>
          </Panel>
        </div>
      </div>

    </div>
  );
}
