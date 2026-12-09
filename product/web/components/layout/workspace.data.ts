import type { ComponentType } from "react";

import StockPage from "../inventory/StockPage";
import ChecklistPage from "../inventory/ChecklistPage";
import EquipmentPage from "../inventory/EquipmentPage";
import InvoicesPage from "../accounting/InvoicesPage";
import PurchasesPage from "../accounting/PurchasesPage";
import LaborPage from "../accounting/LaborPage";
import ItemsPage from "../menu/ItemsPage";
import CostPage from "../menu/CostPage";
import FinancialReportsPage from "../forecasting/ReportsPage";
import TimeClockPage from "../timesheet/TimeClockPage";
import SchedulePage from "../timesheet/SchedulePage";
import DataPage from "../data/DataPage";
import ObservabilityPage from "../data/ObservabilityPage";
import EnginePage from "../data/engine/EnginePage";
import UsersPage from "../settings/UsersPage";
import PermissionsPage from "../settings/PermissionsPage";
import type { WorkspacePickerOption } from "../shared/workspace-picker";

export type NavId =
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
  | "settings.permissions";

type SectionItem = { id: NavId; label: string };

export const navGroups: Array<{ id: NavId; label: string; items: SectionItem[] }> = [
  {
    id: "inventory.stock",
    label: "Inventory",
    items: [
      { id: "inventory.stock", label: "Stock" },
      { id: "inventory.checklist", label: "Checklist" },
      { id: "inventory.equipment", label: "Equipment" },
    ],
  },
  {
    id: "accounting.invoices",
    label: "Accounting",
    items: [
      { id: "accounting.invoices", label: "Invoices" },
      { id: "accounting.purchases", label: "Purchases" },
      { id: "accounting.labor", label: "Labor" },
    ],
  },
  {
    id: "menu.items",
    label: "Menu",
    items: [
      { id: "menu.items", label: "Items" },
      { id: "menu.cost", label: "Cost" },
    ],
  },
  {
    id: "forecasting.reports",
    label: "Forecasting",
    items: [{ id: "forecasting.reports", label: "Financial Reports" }],
  },
  {
    id: "timesheet.clock",
    label: "Timesheet",
    items: [
      { id: "timesheet.clock", label: "Time Clock" },
      { id: "timesheet.schedule", label: "Schedule" },
    ],
  },
  {
    id: "data.db",
    label: "Data",
    items: [
      { id: "data.db", label: "DB" },
      { id: "data.traces", label: "Traces" },
      { id: "data.uptime", label: "Uptime" },
      { id: "data.engine", label: "Engine" },
    ],
  },
  {
    id: "settings.users",
    label: "Settings",
    items: [
      { id: "settings.users", label: "Users" },
      { id: "settings.permissions", label: "Permissions" },
    ],
  },
];

export const pageComponents: Record<NavId, ComponentType<Record<string, unknown>>> = {
  home: () => null,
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


export const workspaceOptions: WorkspacePickerOption[] = [
  { value: "home", label: "AskCarmel", group: "Workspace" },
  ...navGroups.flatMap((group) =>
    group.items.map((item) => ({
      value: item.id,
      label: item.label,
      group: group.label,
    })),
  ),
];
