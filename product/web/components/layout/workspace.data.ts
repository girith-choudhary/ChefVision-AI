import type { ComponentType } from "react";

import ChecklistPage from "../inventory/ChecklistPage";
import ChecklistsPage from "../checklists/ChecklistsPage";
import InventoryPage from "../inventory/InventoryPage";
import AccountingPage from "../accounting/AccountingPage";
import ItemsPage from "../menu/ItemsPage";
import CostPage from "../menu/CostPage";
import FinancialReportsPage from "../forecasting/ReportsPage";
import DataPage from "../data/DataPage";
import ObservabilityPage from "../data/ObservabilityPage";
import EnginePage from "../data/engine/EnginePage";
import UsersPage from "../settings/UsersPage";
import PermissionsPage from "../settings/PermissionsPage";
import SettingsPage from "../settings/SettingsPage";
import type { WorkspacePickerOption } from "../shared/workspace-picker";
import AgentsPage from "../agents/AgentsPage";

export type NavId =
  | "home"
  | "agents"
  | "inventory"
  | "inventory.checklist"
  | "checklists"
  | "accounting"
  | "menu.items"
  | "menu.cost"
  | "forecasting.reports"
  | "data.db"
  | "data.traces"
  | "data.uptime"
  | "data.engine"
  | "settings"
  | "settings.users"
  | "settings.permissions";

type SectionItem = { id: NavId; label: string };

export const navGroups: Array<{ id: NavId; label: string; items: SectionItem[] }> = [
  {
    id: "inventory",
    label: "Inventory",
    items: [
      { id: "inventory", label: "Inventory" },
      { id: "inventory.checklist", label: "Checklist" },
      { id: "checklists", label: "Checklists" },
    ],
  },
  {
    id: "accounting",
    label: "Accounting",
    items: [
      { id: "accounting", label: "Accounting" },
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
  agents: AgentsPage,
  inventory: InventoryPage,
  "inventory.checklist": ChecklistPage,
  checklists: ChecklistsPage,
  accounting: AccountingPage,
  "menu.items": ItemsPage,
  "menu.cost": CostPage,
  "forecasting.reports": FinancialReportsPage,
  "data.db": DataPage,
  "data.traces": ObservabilityPage,
  "data.uptime": ObservabilityPage,
  "data.engine": EnginePage,
  settings: SettingsPage,
  "settings.users": UsersPage,
  "settings.permissions": PermissionsPage,
};


export const workspaceOptions: WorkspacePickerOption[] = [
  { value: "all", label: "All", group: "Workspace" },
  { value: "agents", label: "Agents", group: "Workspace" },
  { value: "inventory", label: "Inventory", group: "Workspace" },
  { value: "checklists", label: "Checklists", group: "Workspace" },
  { value: "accounting", label: "Accounting", group: "Workspace" },
  { value: "menu.items", label: "Menu", group: "Workspace" },
  { value: "data.traces", label: "Traces", group: "Data" },
  { value: "settings", label: "Settings", group: "Settings" },
];

export const UI_INSPECTOR_VALUE = "ui-inspector";
export const TRACES_VALUE = "data.traces";

const adminOnlyWorkspaceValues = new Set<string>([TRACES_VALUE]);

const uiInspectorOption: WorkspacePickerOption = {
  value: UI_INSPECTOR_VALUE,
  label: "UI inspector",
  group: "Settings",
};

export function workspaceOptionsFor(isAdmin: boolean): WorkspacePickerOption[] {
  const options = isAdmin
    ? workspaceOptions
    : workspaceOptions.filter(
        (option) => !adminOnlyWorkspaceValues.has(option.value)
      );
  if (!isAdmin) return options;
  const settingsIndex = options.findIndex(
    (option) => option.group === "Settings"
  );
  if (settingsIndex === -1) return [...options, uiInspectorOption];
  return [
    ...options.slice(0, settingsIndex),
    uiInspectorOption,
    ...options.slice(settingsIndex),
  ];
}
