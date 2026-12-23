"use client";

import { Activity, GitBranch } from "lucide-react";
import { useAuth } from "@/components/auth/auth-provider";
import TracesPage from "./TracesPage";
import UptimePage from "./UptimePage";

type ObservabilityView = "data.traces" | "data.uptime";

type ObservabilityPageProps = {
  pageId?: ObservabilityView;
  onNavigate?: (pageId: ObservabilityView) => void;
};

const focusRing =
  "outline-none focus-visible:ring-2 focus-visible:ring-app-ring";

export default function ObservabilityPage({
  pageId = "data.traces",
  onNavigate,
}: ObservabilityPageProps) {
  const { user } = useAuth();
  const canViewTraces = Boolean(user?.is_admin);
  const activeView =
    pageId === "data.uptime" || !canViewTraces ? "data.uptime" : "data.traces";
  const views = [
    ...(canViewTraces
      ? [{ id: "data.traces" as const, label: "Traces", icon: GitBranch }]
      : []),
    { id: "data.uptime" as const, label: "Uptime", icon: Activity },
  ];

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-start">
        <div className="flex h-10 items-center rounded-xl bg-app-hover p-1">
          {views.map((view) => (
            <button
              key={view.id}
              type="button"
              onClick={() => onNavigate?.(view.id)}
              className={`inline-flex h-8 items-center gap-1.5 rounded-lg px-3 text-xs font-semibold transition-colors ${focusRing} ${
                activeView === view.id
                  ? "bg-app-elevated text-app-fg shadow-sm"
                  : "text-app-muted hover:text-app-fg"
              }`}
            >
              <view.icon className="size-3.5" />
              {view.label}
            </button>
          ))}
        </div>
      </div>

      {activeView === "data.traces" && canViewTraces ? (
        <TracesPage hideHeader />
      ) : (
        <UptimePage hideHeader />
      )}
    </div>
  );
}
