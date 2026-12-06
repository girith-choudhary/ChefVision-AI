"use client";

import { Activity, GitBranch } from "lucide-react";
import TracesPage from "./TracesPage";
import UptimePage from "./UptimePage";
import { PageHeader } from "../../shared/ui";

type ObservabilityView = "data.traces" | "data.uptime";

type ObservabilityPageProps = {
  pageId?: ObservabilityView;
  onNavigate?: (pageId: ObservabilityView) => void;
};

const focusRing =
  "outline-none focus-visible:ring-2 focus-visible:ring-emerald-500/50 focus-visible:ring-offset-2";

export default function ObservabilityPage({
  pageId = "data.traces",
  onNavigate,
}: ObservabilityPageProps) {
  const activeView = pageId === "data.uptime" ? "data.uptime" : "data.traces";

  return (
    <div className="space-y-4">
      <PageHeader
        title={activeView === "data.traces" ? "Traces" : "Uptime"}
        action={
          <div className="flex h-10 items-center rounded-xl bg-slate-100 p-1">
            {[
              { id: "data.traces" as const, label: "Traces", icon: GitBranch },
              { id: "data.uptime" as const, label: "Uptime", icon: Activity },
            ].map((view) => (
              <button
                key={view.id}
                type="button"
                onClick={() => onNavigate?.(view.id)}
                className={`inline-flex h-8 items-center gap-1.5 rounded-lg px-3 text-xs font-semibold transition-colors ${focusRing} ${
                  activeView === view.id ? "bg-white text-slate-900 shadow-xs" : "text-slate-500 hover:text-slate-700"
                }`}
              >
                <view.icon className="size-3.5" />
                {view.label}
              </button>
            ))}
          </div>
        }
      />

      {activeView === "data.traces" ? (
        <TracesPage hideHeader />
      ) : (
        <UptimePage hideHeader />
      )}
    </div>
  );
}
