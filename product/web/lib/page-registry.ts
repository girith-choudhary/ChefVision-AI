/**
 * Page registry — the app's page database.
 * One entry per sidebar tab; ids match the sidebar's nav ids 1:1.
 */

export type PageParentId =
  | "home"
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
  | "settings.users"
  | "settings.permissions"

export type PageEntry = {
  id: string;
  parent: PageParentId;
  parentLabel: string;
  name: string;
  description: string;
  kind: "page" | "view" | "detail" | "modal";
  keywords?: string[];
};

export const pageRegistry: PageEntry[] = [
  { id: "home", parent: "home", parentLabel: "Home", name: "AskCarmel", description: "Chat with Carmel about stock, recipes, invoices, costs, and trends.", kind: "page", keywords: ["chat", "ai", "assistant", "ask", "carmel", "home"] },
  { id: "inventory", parent: "inventory", parentLabel: "Inventory", name: "Inventory", description: "Stock and equipment in one workspace.", kind: "page", keywords: ["stock", "equipment", "inventory", "low", "par"] },
  { id: "inventory.checklist", parent: "inventory.checklist", parentLabel: "Inventory", name: "Checklist", description: "Daily, weekly, and monthly checklists and SOPs.", kind: "page", keywords: ["sop", "daily", "weekly", "haccp"] },
  { id: "checklists", parent: "checklists", parentLabel: "Inventory", name: "Checklists", description: "Workflow checklists with steps, runs, and assignments.", kind: "page", keywords: ["workflow", "steps", "runs", "assign"] },
  { id: "accounting", parent: "accounting", parentLabel: "Accounting", name: "Accounting", description: "Invoices, purchase orders, and labor in one workflow.", kind: "page", keywords: ["accounting", "invoice", "purchase order", "labor"] },
  { id: "menu.items", parent: "menu.items", parentLabel: "Menu", name: "Items", description: "Recipes and prep recipes with costs, ingredients, and labels.", kind: "page", keywords: ["recipes", "dishes", "ingredients"] },
  { id: "menu.cost", parent: "menu.cost", parentLabel: "Menu", name: "Cost", description: "Cost per dish from live ingredient pricing and yields.", kind: "page", keywords: ["cost", "margin", "pricing"] },
  { id: "forecasting.reports", parent: "forecasting.reports", parentLabel: "Forecasting", name: "Financial Reports", description: "Daily P&L, food cost, spending and budgets, and sales trends.", kind: "page", keywords: ["p&l", "food cost", "budgets", "trends"] },
  { id: "data.db", parent: "data.db", parentLabel: "Data", name: "DB", description: "Browse tables and records from the relational database.", kind: "page", keywords: ["database", "db", "tables", "records", "schema"] },
  { id: "data.traces", parent: "data.traces", parentLabel: "Data", name: "Traces", description: "Step-by-step traces of every agent run.", kind: "page", keywords: ["traces", "agent runs", "spans"] },
  { id: "data.uptime", parent: "data.uptime", parentLabel: "Data", name: "Uptime", description: "90-day status page for every pipeline, with incident logs.", kind: "page", keywords: ["uptime", "status", "incidents"] },
  { id: "data.engine", parent: "data.engine", parentLabel: "Data", name: "Engine", description: "Manage data engine connections, pipelines, and transformations.", kind: "page", keywords: ["engine", "pipeline", "etl", "transform"] },
  { id: "settings.users", parent: "settings.users", parentLabel: "Settings", name: "Users", description: "Team members, roles, and account status.", kind: "page", keywords: ["team", "invite", "accounts"] },
  { id: "settings.permissions", parent: "settings.permissions", parentLabel: "Settings", name: "Permissions", description: "Roles and the permissions each role holds.", kind: "page", keywords: ["roles", "permissions", "access"] },
];

export function getPageById(id: string): PageEntry | undefined {
  return pageRegistry.find((entry) => entry.id === id);
}

export function pagesByParent(parent: PageParentId): PageEntry[] {
  return pageRegistry.filter((entry) => entry.parent === parent);
}

export function searchPages(query: string): PageEntry[] {
  const q = query.trim().toLowerCase();
  if (!q) return [];
  return pageRegistry.filter(
    (entry) =>
      entry.name.toLowerCase().includes(q) ||
      entry.description.toLowerCase().includes(q) ||
      entry.keywords?.some((keyword) => keyword.toLowerCase().includes(q))
  );
}

export function resolvePageByTab(parent: PageParentId): PageEntry | undefined {
  return pageRegistry.find((entry) => entry.parent === parent);
}
