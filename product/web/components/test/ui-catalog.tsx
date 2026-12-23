import type { ReactNode } from "react";

import AccountingPage from "@/components/accounting/AccountingPage";
import InvoicesPage from "@/components/accounting/InvoicesPage";
import AgentsPage from "@/components/agents/AgentsPage";
import ChecklistsPage from "@/components/checklists/ChecklistsPage";
import DataPage from "@/components/data/DataPage";
import ObservabilityPage from "@/components/data/ObservabilityPage";
import EnginePage from "@/components/data/engine/EnginePage";
import FinancialReportsPage from "@/components/forecasting/ReportsPage";
import ChecklistPage from "@/components/inventory/ChecklistPage";
import EquipmentPage from "@/components/inventory/EquipmentPage";
import InventoryPage from "@/components/inventory/InventoryPage";
import { LoginForm } from "@/components/login-form";
import MainAgentSurface from "@/components/main/MainAgentSurface";
import CostPage from "@/components/menu/CostPage";
import ItemsPage from "@/components/menu/ItemsPage";
import { OnboardingFlow } from "@/components/onboarding/OnboardingFlow";
import PermissionsPage from "@/components/settings/PermissionsPage";
import SettingsPage from "@/components/settings/SettingsPage";
import UsersPage from "@/components/settings/UsersPage";

export type TestUi = {
  slug: string;
  label: string;
  description: string;
};

export type TestUiGroup = {
  label: string;
  items: TestUi[];
};

export const testUiGroups: TestUiGroup[] = [
  {
    label: "Auth",
    items: [
      { slug: "login", label: "Login", description: "Login and signup form" },
      { slug: "onboarding", label: "Onboarding", description: "First-run setup flow" },
    ],
  },
  {
    label: "Workspace",
    items: [
      { slug: "home", label: "Home", description: "Agent chat surface" },
      { slug: "agents", label: "Agents", description: "AI agent management" },
    ],
  },
  {
    label: "Inventory",
    items: [
      { slug: "inventory", label: "Inventory", description: "Stock overview" },
      { slug: "inventory-checklist", label: "Checklist", description: "Inventory checklist" },
      { slug: "checklists", label: "Checklists", description: "Operational checklists" },
      { slug: "equipment", label: "Equipment", description: "Kitchen equipment" },
    ],
  },
  {
    label: "Accounting",
    items: [
      { slug: "accounting", label: "Accounting", description: "Accounting workspace" },
      { slug: "invoices", label: "Invoices", description: "Invoice upload and review" },
    ],
  },
  {
    label: "Menu",
    items: [
      { slug: "menu-items", label: "Items", description: "Menu items" },
      { slug: "menu-cost", label: "Cost", description: "Menu cost analysis" },
    ],
  },
  {
    label: "Forecasting",
    items: [
      {
        slug: "financial-reports",
        label: "Financial Reports",
        description: "Financial reports",
      },
    ],
  },
  {
    label: "Data",
    items: [
      { slug: "data-db", label: "DB", description: "Database view" },
      { slug: "traces", label: "Traces", description: "Request traces" },
      { slug: "uptime", label: "Uptime", description: "Service uptime" },
      { slug: "engine", label: "Engine", description: "Data engine" },
    ],
  },
  {
    label: "Settings",
    items: [
      { slug: "settings", label: "Settings", description: "Account settings" },
      { slug: "users", label: "Users", description: "Team users" },
      { slug: "permissions", label: "Permissions", description: "Roles and permissions" },
    ],
  },
];

export const testUiEntries = testUiGroups.flatMap((group) => group.items);

export function findTestUi(slug: string): TestUi | undefined {
  return testUiEntries.find((entry) => entry.slug === slug);
}

export function renderTestUi(slug: string): ReactNode {
  switch (slug) {
    case "login":
      return (
        <div className="mx-auto w-full max-w-sm py-4">
          <LoginForm />
        </div>
      );
    case "onboarding":
      return <OnboardingFlow embedded />;
    case "home":
      return (
        <MainAgentSurface
          onAction={() => {}}
          pendingCalls={[]}
          pendingPrompt={null}
          pendingSteps={[]}
          pendingText=""
          pendingVisual={false}
          thinking={false}
        />
      );
    case "agents":
      return <AgentsPage />;
    case "inventory":
      return <InventoryPage />;
    case "inventory-checklist":
      return <ChecklistPage />;
    case "checklists":
      return <ChecklistsPage />;
    case "equipment":
      return <EquipmentPage />;
    case "accounting":
      return <AccountingPage />;
    case "invoices":
      return <InvoicesPage />;
    case "menu-items":
      return <ItemsPage />;
    case "menu-cost":
      return <CostPage />;
    case "financial-reports":
      return <FinancialReportsPage />;
    case "data-db":
      return <DataPage />;
    case "traces":
      return <ObservabilityPage pageId="data.traces" />;
    case "uptime":
      return <ObservabilityPage pageId="data.uptime" />;
    case "engine":
      return <EnginePage />;
    case "settings":
      return <SettingsPage />;
    case "users":
      return <UsersPage />;
    case "permissions":
      return <PermissionsPage />;
    default:
      return null;
  }
}
