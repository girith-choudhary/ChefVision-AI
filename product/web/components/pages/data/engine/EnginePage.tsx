"use client";

import { useEffect, useState } from "react";
import {
  BookMarked,
  CalendarClock,
  CircleStop,
  Coins,
  CreditCard,
  MessagesSquare,
  PlayCircle,
  RefreshCw,
  ShoppingCart,
  ThermometerSun,
} from "lucide-react";
import KernelEditor from "./KernelEditor";
import { PageHeader } from "../../../shared/ui";

type EngineView = "sources" | "kernel";
type SourceState = "connected" | "attention" | "offline";

type DataSource = {
  id: string;
  name: string;
  destination: string;
  mode: "Read-only" | "Write";
  cadence: string;
  lastRun: string;
  state: SourceState;
  capabilities: string[];
};

const sources: DataSource[] = [
  {
    id: "pos",
    name: "POS",
    destination: "Inventory and reporting",
    mode: "Read-only",
    cadence: "Hourly",
    lastRun: "Not run",
    state: "attention",
    capabilities: [
      "POS sales data connections to improve inventory accuracy",
      "Read-only POS data connections",
      "POS sales data import",
      "Product mix (PMIX) data import",
      "Daily sales entries and reporting",
    ],
  },
  {
    id: "labor",
    name: "Labor",
    destination: "Cost analysis",
    mode: "Read-only",
    cadence: "Daily",
    lastRun: "Not run",
    state: "offline",
    capabilities: ["Labor data import from supported systems"],
  },
  {
    id: "accounting",
    name: "Accounting",
    destination: "Accounting ledger",
    mode: "Write",
    cadence: "After publish",
    lastRun: "Not run",
    state: "attention",
    capabilities: [
      "Transfer invoice data into supported accounting systems",
      "Accounting software integration",
      "Invoice-to-accounting data transfer",
    ],
  },
  {
    id: "vendor",
    name: "Vendor orders",
    destination: "Supplier platforms",
    mode: "Write",
    cadence: "Manual",
    lastRun: "Not run",
    state: "offline",
    capabilities: ["Orders placed through supported vendor integrations"],
  },
  {
    id: "messaging",
    name: "AI messaging",
    destination: "AskCarmel and chat",
    mode: "Read-only",
    cadence: "Live",
    lastRun: "Not run",
    state: "connected",
    capabilities: ["Chat-based access through supported AI and messaging integrations"],
  },
];

const sourceIcons = {
  pos: ThermometerSun,
  labor: CalendarClock,
  accounting: CreditCard,
  vendor: ShoppingCart,
  messaging: MessagesSquare,
} as const;

const stateStyles: Record<SourceState, string> = {
  connected: "bg-emerald-50 text-emerald-700",
  attention: "bg-amber-50 text-amber-700",
  offline: "bg-slate-100 text-slate-600",
};

const focusRing =
  "outline-none focus-visible:ring-2 focus-visible:ring-emerald-500/50 focus-visible:ring-offset-2";

export default function EnginePage() {
  const [view, setView] = useState<EngineView>("sources");
  const [busyActions, setBusyActions] = useState<string[]>([]);
  const [sourceStates, setSourceStates] = useState<Record<string, SourceState>>(
    Object.fromEntries(sources.map((source) => [source.id, source.state])),
  );
  const [lastRuns, setLastRuns] = useState<Record<string, string>>(
    Object.fromEntries(sources.map((source) => [source.id, source.lastRun])),
  );
  const [pausedSources, setPausedSources] = useState<string[]>([]);

  useEffect(() => {
    const timers = busyActions.map((action) =>
      window.setTimeout(() => {
        setBusyActions((current) => current.filter((value) => value !== action));
      }, 900),
    );

    return () => timers.forEach((timer) => window.clearTimeout(timer));
  }, [busyActions]);

  const runAction = (sourceId: string, action: "Test" | "Sync") => {
    const actionKey = `${sourceId}:${action}`;
    setBusyActions((current) => [...current, actionKey]);
    if (action === "Test") {
      setSourceStates((current) => ({ ...current, [sourceId]: "connected" }));
    }
    if (action === "Sync") {
      setSourceStates((current) => ({ ...current, [sourceId]: "connected" }));
      setLastRuns((current) => ({ ...current, [sourceId]: "Just now" }));
    }
  };

  const togglePause = (sourceId: string) => {
    setPausedSources((current) =>
      current.includes(sourceId) ? current.filter((value) => value !== sourceId) : [...current, sourceId],
    );
  };

  return (
    <div className="space-y-4">
      <PageHeader
        title="Engine"
        action={
          <div className="flex h-10 items-center rounded-xl bg-slate-100 p-1">
            {[
              { id: "sources" as const, label: "Sources", icon: BookMarked },
              { id: "kernel" as const, label: "Kernel", icon: Coins },
            ].map((entry) => (
              <button
                key={entry.id}
                type="button"
                onClick={() => setView(entry.id)}
                className={`inline-flex h-8 items-center gap-1.5 rounded-lg px-3 text-xs font-semibold transition-colors ${focusRing} ${
                  view === entry.id ? "bg-white text-slate-900 shadow-xs" : "text-slate-500 hover:text-slate-700"
                }`}
              >
                <entry.icon className="size-3.5" />
                {entry.label}
              </button>
            ))}
          </div>
        }
      />

      {view === "kernel" ? (
        <KernelEditor />
      ) : (
        <section className="overflow-hidden rounded-2xl border border-slate-100 bg-white">
          <div className="hidden border-b border-slate-100 px-4 py-2.5 text-xs font-semibold text-slate-500 md:grid md:grid-cols-[180px_150px_minmax(0,1fr)_260px]">
            <span>Source</span>
            <span>Flow</span>
            <span>Coverage</span>
            <span>Controls</span>
          </div>

          <div>
            {sources.map((source) => {
              const paused = pausedSources.includes(source.id);
              const state = paused ? "offline" : sourceStates[source.id];
              const Icon = sourceIcons[source.id as keyof typeof sourceIcons];
              const testing = busyActions.includes(`${source.id}:Test`);
              const syncing = busyActions.includes(`${source.id}:Sync`);

              return (
                <article
                  key={source.id}
                  className="grid gap-3 border-b border-slate-50 p-4 last:border-0 md:grid-cols-[180px_150px_minmax(0,1fr)_260px] md:items-start"
                >
                  <div className="flex min-w-0 items-center gap-2">
                    <span className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-slate-100">
                      <Icon className="size-4 text-slate-600" />
                    </span>
                    <div className="min-w-0">
                      <p className="truncate text-sm font-semibold text-slate-900">{source.name}</p>
                      <span className={`mt-1 inline-flex rounded px-1.5 py-0.5 text-[10px] font-semibold ${stateStyles[state]}`}>
                        {paused ? "Paused" : state === "connected" ? "Connected" : state === "attention" ? "Needs setup" : "Offline"}
                      </span>
                    </div>
                  </div>

                  <div className="space-y-1 text-xs text-slate-600">
                    <p className="truncate">
                      <span className="font-semibold text-slate-800">{source.destination}</span>
                    </p>
                    <p>{source.mode}</p>
                    <p>{source.cadence}</p>
                    <p>{syncing ? "Syncing" : `Last run ${lastRuns[source.id]}`}</p>
                  </div>

                  <div className="flex min-w-0 flex-wrap gap-1.5">
                    {source.capabilities.map((capability) => (
                      <span
                        key={capability}
                        className="inline-flex min-w-0 rounded-md bg-slate-100 px-2 py-1 text-[11px] font-medium text-slate-600"
                      >
                        {capability}
                      </span>
                    ))}
                  </div>

                  <div className="flex flex-wrap gap-2 md:justify-end">
                    <button
                      type="button"
                      onClick={() => runAction(source.id, "Test")}
                      disabled={testing || syncing}
                      className={`inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-200 px-3 text-xs font-semibold text-slate-700 transition-colors hover:bg-slate-50 disabled:opacity-50 ${focusRing}`}
                    >
                      <PlayCircle className="size-3.5" />
                      {testing ? "Testing" : "Test"}
                    </button>
                    <button
                      type="button"
                      onClick={() => runAction(source.id, "Sync")}
                      disabled={testing || syncing}
                      className={`inline-flex h-9 items-center gap-1.5 rounded-lg bg-slate-900 px-3 text-xs font-semibold text-white transition-colors hover:bg-slate-800 disabled:opacity-50 ${focusRing}`}
                    >
                      <RefreshCw className={`size-3.5 ${syncing ? "motion-safe:animate-spin" : ""}`} />
                      {syncing ? "Syncing" : "Sync"}
                    </button>
                    <button
                      type="button"
                      onClick={() => togglePause(source.id)}
                      className={`inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-200 px-3 text-xs font-semibold text-slate-700 transition-colors hover:bg-slate-50 ${focusRing}`}
                    >
                      <CircleStop className="size-3.5" />
                      {paused ? "Resume" : "Pause"}
                    </button>
                  </div>
                </article>
              );
            })}
          </div>
        </section>
      )}
    </div>
  );
}
