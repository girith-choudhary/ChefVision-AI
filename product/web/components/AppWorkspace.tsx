"use client";

import { useState } from "react";
import {
  Boxes,
  ChevronDown,
  ChevronLeft,
  Clock,
  Database,
  House,
  Landmark,
  PanelLeftClose,
  PanelLeftOpen,
  Search,
  Settings,
  Sparkles,
  TrendingUp,
  Utensils,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { resolvePageByTab, searchPages, type PageEntry } from "../lib/page-registry";
import FeedbackLauncher from "./shared/FeedbackLauncher";
import HomePage from "./pages/home/HomePage";
import StockPage from "./pages/inventory/StockPage";
import ChecklistPage from "./pages/inventory/ChecklistPage";
import EquipmentPage from "./pages/inventory/EquipmentPage";
import InvoicesPage from "./pages/accounting/InvoicesPage";
import PurchasesPage from "./pages/accounting/PurchasesPage";
import LaborPage from "./pages/accounting/LaborPage";
import ItemsPage from "./pages/menu/ItemsPage";
import CostPage from "./pages/menu/CostPage";
import FinancialReportsPage from "./pages/forecasting/ReportsPage";
import TimeClockPage from "./pages/timesheet/TimeClockPage";
import SchedulePage from "./pages/timesheet/SchedulePage";
import DataPage from "./pages/data/DataPage";
import ObservabilityPage from "./pages/data/ObservabilityPage";
import EnginePage from "./pages/data/engine/EnginePage";
import UsersPage from "./pages/settings/UsersPage";
import PermissionsPage from "./pages/settings/PermissionsPage";

type NavId =
  | "home"
  | "inventory.stock"
  | "inventory.checklist"
  | "inventory.equipment"
  | "accounting.invoices"
  | "accounting.purchases"
  | "accounting.labor"
  | "menu.items"
  | "menu.cost"
  | "forecasting.reports"
  | "timesheet.clock"
  | "timesheet.schedule"
  | "data.db"
  | "data.traces"
  | "data.uptime"
  | "data.engine"
  | "settings.users"
  | "settings.permissions"

type SectionItem = { id: NavId; label: string };

const navGroups: Array<{
  id: NavId;
  label: string;
  icon: LucideIcon;
  items: SectionItem[];
}> = [
  {
    id: "inventory.stock",
    label: "Inventory",
    icon: Boxes,
    items: [
      { id: "inventory.stock", label: "Stock" },
      { id: "inventory.checklist", label: "Checklist" },
      { id: "inventory.equipment", label: "Equipment" },
    ],
  },
  {
    id: "accounting.invoices",
    label: "Accounting",
    icon: Landmark,
    items: [
      { id: "accounting.invoices", label: "Invoices" },
      { id: "accounting.purchases", label: "Purchases" },
      { id: "accounting.labor", label: "Labor" },
    ],
  },
  {
    id: "menu.items",
    label: "Menu",
    icon: Utensils,
    items: [
      { id: "menu.items", label: "Items" },
      { id: "menu.cost", label: "Cost" },
    ],
  },
  {
    id: "forecasting.reports",
    label: "Forecasting",
    icon: TrendingUp,
    items: [{ id: "forecasting.reports", label: "Financial Reports" }],
  },
  {
    id: "timesheet.clock",
    label: "Timesheet",
    icon: Clock,
    items: [
      { id: "timesheet.clock", label: "Time Clock" },
      { id: "timesheet.schedule", label: "Schedule" },
    ],
  },
  {
    id: "data.db",
    label: "Data",
    icon: Database,
    items: [
      { id: "data.db", label: "DB" },
      { id: "data.traces", label: "Traces" },
      { id: "data.uptime", label: "Uptime" },
    ],
  },
  {
    id: "settings.users",
    label: "Settings",
    icon: Settings,
    items: [
      { id: "settings.users", label: "Users" },
      { id: "settings.permissions", label: "Permissions" },
    ],
  },
];

const PAGE_COMPONENTS: Record<NavId, React.ComponentType<Record<string, unknown>>> = {
  home: HomePage,
  "inventory.stock": StockPage,
  "inventory.checklist": ChecklistPage,
  "inventory.equipment": EquipmentPage,
  "accounting.invoices": InvoicesPage,
  "accounting.purchases": PurchasesPage,
  "accounting.labor": LaborPage,
  "menu.items": ItemsPage,
  "menu.cost": CostPage,
  "forecasting.reports": FinancialReportsPage,
  "timesheet.clock": TimeClockPage,
  "timesheet.schedule": SchedulePage,
  "data.db": DataPage,
  "data.traces": ObservabilityPage,
  "data.uptime": ObservabilityPage,
  "data.engine": EnginePage,
  "settings.users": UsersPage,
  "settings.permissions": PermissionsPage,
};

export default function AppWorkspace() {
  const [activePage, setActivePage] = useState<NavId>("home");
  const [sidebarCollapsed, setSidebarCollapsed] = useState(true);
  const [pageQuery, setPageQuery] = useState("");
  const [openGroups, setOpenGroups] = useState<Partial<Record<NavId, boolean>>>(
    Object.fromEntries(navGroups.map((group) => [group.id, false]))
  );

  const pageResults: PageEntry[] = searchPages(pageQuery).slice(0, 8);
  const currentViewEntry = resolvePageByTab(activePage) ?? null;

  function toggleGroup(id: NavId) {
    setOpenGroups((current) => ({ ...current, [id]: !(current[id] ?? false) }));
  }

  function expandAndOpenGroup(id: NavId) {
    setSidebarCollapsed(false);
    setOpenGroups((current) => ({ ...current, [id]: true }));
  }

  function navigateToPage(entry: PageEntry) {
    const group = navGroups.find((candidate) =>
      candidate.items.some((item) => item.id === entry.parent)
    );
    if (group) {
      setOpenGroups((current) => ({ ...current, [group.id]: true }));
    }
    setActivePage(entry.parent);
    setPageQuery("");
  }

  return (
    <div className="flex h-full min-h-0 bg-chrome">
      <aside
        className={`relative z-10 flex shrink-0 flex-col overflow-hidden bg-chrome transition-[width] duration-200 ${
          sidebarCollapsed ? "w-13" : "w-56"
        }`}
      >
        <div className="flex h-14 shrink-0 items-center gap-2.5 px-3">
          {!sidebarCollapsed && (
            <span className="min-w-0 flex-1 pl-1.5 font-display text-xl tracking-tight text-slate-900 sm:translate-y-3 sm:text-2xl">
              Carmel
            </span>
          )}
          <button
            type="button"
            onClick={() => setSidebarCollapsed((value) => !value)}
            aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            title={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-slate-500 transition-colors hover:bg-white/60 hover:text-slate-900 ${
              sidebarCollapsed ? "" : "sm:translate-y-3"
            }`}
          >
            {sidebarCollapsed ? <PanelLeftOpen className="h-5 w-5" /> : <ChevronLeft className="h-5 w-5" />}
          </button>
        </div>

        {sidebarCollapsed ? (
          <div className="mt-1 flex justify-center pb-2">
            <button
              type="button"
              onClick={() => setSidebarCollapsed(false)}
              aria-label="Expand sidebar to search"
              title="Search"
              className="flex h-9 w-9 items-center justify-center rounded-xl text-slate-500 transition-colors hover:bg-white/60 hover:text-slate-900"
            >
              <Search className="h-4.5 w-4.5" />
            </button>
          </div>
        ) : (
          <div className="relative mt-1 px-3 pb-2 sm:mt-7">
            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                type="search"
                placeholder="Search pages, tools, reports…"
                value={pageQuery}
                onChange={(event) => setPageQuery(event.target.value)}
                className="h-9 w-full rounded-lg bg-white/80 pl-9 pr-3 text-sm text-slate-700 outline-none placeholder:text-slate-400 focus:bg-white"
              />
            </div>
            {pageQuery.trim().length >= 2 && (
              <div className="absolute inset-x-3 top-full z-30 mt-1.5 overflow-hidden rounded-xl border border-slate-100 bg-white shadow-lg">
                {pageResults.length === 0 ? (
                  <p className="px-4 py-3 text-[11px] text-slate-400">No pages match “{pageQuery}”.</p>
                ) : (
                  pageResults.map((entry) => (
                    <button
                      key={entry.id}
                      type="button"
                      onClick={() => navigateToPage(entry)}
                      className="flex w-full items-start justify-between gap-3 px-4 py-2.5 text-left transition-colors hover:bg-slate-50"
                    >
                      <div className="min-w-0">
                        <div className="truncate text-xs font-semibold text-slate-900">{entry.name}</div>
                        <div className="mt-0.5 truncate text-[10px] text-slate-500">{entry.description}</div>
                      </div>
                      <span className="shrink-0 rounded bg-slate-100 px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-wide text-slate-500">
                        {entry.parentLabel}
                      </span>
                    </button>
                  ))
                )}
              </div>
            )}
          </div>
        )}

        <nav
          className={`app-scrollbar min-h-0 flex-1 overflow-y-auto pb-3 ${
            sidebarCollapsed ? "flex flex-col items-center px-1.5" : "px-3"
          }`}
          aria-label="Product navigation"
        >
          {sidebarCollapsed ? (
            <div className="flex flex-col gap-2">
              <button
                type="button"
                onClick={() => setActivePage("home")}
                title="Home"
                className={`flex h-10 w-10 items-center justify-center rounded-xl transition-colors ${
                  activePage === "home"
                    ? "bg-white text-slate-900"
                    : "text-slate-500 hover:bg-white/60 hover:text-slate-900"
                }`}
              >
                <House className="h-5 w-5" />
              </button>
              {navGroups.map((group) => {
                const containsActive = group.items.some((item) => item.id === activePage);
                return (
                  <button
                    key={group.id}
                    type="button"
                    onClick={() => expandAndOpenGroup(group.id)}
                    title={group.label}
                    aria-label={group.label}
                    className={`flex h-10 w-10 items-center justify-center rounded-xl transition-colors ${
                      containsActive
                        ? "bg-white text-slate-900"
                        : "text-slate-500 hover:bg-white/60 hover:text-slate-900"
                    }`}
                  >
                    <group.icon className="h-5 w-5" />
                  </button>
                );
              })}
            </div>
          ) : (
            <>
              <button
                type="button"
                onClick={() => setActivePage("home")}
                aria-current={activePage === "home" ? "page" : undefined}
                className={`mb-1 flex h-10 w-full items-center gap-2.5 rounded-xl px-2.5 text-sm transition-colors ${
                  activePage === "home"
                    ? "bg-white text-slate-900"
                    : "font-medium text-slate-600 hover:bg-white/60 hover:text-slate-900"
                }`}
              >
                <House className="h-4.5 w-4.5 shrink-0 text-slate-400" />
                Home
              </button>

              {navGroups.map((group) => {
                const open = openGroups[group.id] ?? false;
                const containsActive = group.items.some((item) => item.id === activePage);
                return (
                  <div key={group.id} className="mb-0.5">
                    <button
                      type="button"
                      onClick={() => toggleGroup(group.id)}
                      aria-expanded={open}
                      className={`flex h-10 w-full items-center gap-2.5 rounded-xl px-2.5 text-sm transition-colors ${
                        containsActive ? "text-slate-900" : "font-medium text-slate-600 hover:text-slate-900"
                      }`}
                    >
                      <group.icon className="h-4.5 w-4.5 shrink-0 text-slate-400" />
                      <span className="min-w-0 flex-1 truncate text-left">{group.label}</span>
                      <ChevronDown
                        className={`h-3.5 w-3.5 shrink-0 text-slate-400 transition-transform duration-200 ${
                          open ? "rotate-0" : "-rotate-90"
                        }`}
                      />
                    </button>
                    {open && (
                      <div className="ml-[18px] flex flex-col border-l border-slate-200 pl-2">
                        {group.items.map((item) => {
                          const active = activePage === item.id;
                          return (
                            <button
                              key={item.id}
                              type="button"
                              onClick={() => setActivePage(item.id)}
                              aria-current={active ? "page" : undefined}
                              title={item.label}
                              className={`flex h-9 w-full items-center rounded-lg px-2.5 text-sm transition-colors ${
                                active
                                  ? "bg-white text-slate-900"
                                  : "font-medium text-slate-600 hover:bg-white/60 hover:text-slate-900"
                              }`}
                            >
                              <span className="min-w-0 flex-1 truncate text-left">{item.label}</span>
                            </button>
                          );
                        })}
                      </div>
                    )}
                  </div>
                );
              })}
            </>
          )}
        </nav>

      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <main
          className={`app-scrollbar mb-3 mr-3 min-h-0 flex-1 overflow-y-auto ${
            activePage === "home"
              ? "overflow-hidden"
              : "rounded-xl bg-surface p-4 sm:p-6"
          }`}
        >
          {(() => {
            if (activePage === "data.traces" || activePage === "data.uptime") {
              return <ObservabilityPage onNavigate={setActivePage} pageId={activePage} />;
            }

            const PageComponent = PAGE_COMPONENTS[activePage];
            return <PageComponent />;
          })()}
        </main>
      </div>

      {activePage !== "home" && (
        <FeedbackLauncher
          pageId={currentViewEntry?.id ?? null}
          pageName={currentViewEntry?.name ?? null}
        />
      )}
    </div>
  );
}
