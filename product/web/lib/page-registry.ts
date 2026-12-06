/**
 * Page registry — the app's page database.
 * One entry per sidebar tab; ids match the sidebar's nav ids 1:1.
 */

export type PageParentId =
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
  { id: "inventory.stock", parent: "inventory.stock", parentLabel: "Inventory", name: "Stock", description: "Items at or below par: out of stock, low, and running-low alerts.", kind: "page", keywords: ["stock", "low", "par", "inventory"] },
  { id: "inventory.checklist", parent: "inventory.checklist", parentLabel: "Inventory", name: "Checklist", description: "Daily, weekly, and monthly checklists and SOPs.", kind: "page", keywords: ["sop", "daily", "weekly", "haccp"] },
  { id: "inventory.equipment", parent: "inventory.equipment", parentLabel: "Inventory", name: "Equipment", description: "Equipment register, work orders, and maintenance schedules.", kind: "page", keywords: ["assets", "machines", "maintenance"] },
  { id: "accounting.invoices", parent: "accounting.invoices", parentLabel: "Accounting", name: "Invoices", description: "Capture invoices by photo, PDF, or email; track extraction to published.", kind: "page", keywords: ["invoice", "upload", "ocr"] },
  { id: "accounting.purchases", parent: "accounting.purchases", parentLabel: "Accounting", name: "Purchases", description: "Bill payment workflows: schedule, partial, and full payments.", kind: "page", keywords: ["bills", "payments", "payable"] },
  { id: "accounting.labor", parent: "accounting.labor", parentLabel: "Accounting", name: "Labor", description: "Hours, overtime, and labor cost as a share of sales, by day.", kind: "page", keywords: ["labor", "hours", "overtime"] },
  { id: "menu.items", parent: "menu.items", parentLabel: "Menu", name: "Items", description: "Recipes and prep recipes with costs, ingredients, and labels.", kind: "page", keywords: ["recipes", "dishes", "ingredients"] },
  { id: "menu.cost", parent: "menu.cost", parentLabel: "Menu", name: "Cost", description: "Cost per dish from live ingredient pricing and yields.", kind: "page", keywords: ["cost", "margin", "pricing"] },
  { id: "forecasting.reports", parent: "forecasting.reports", parentLabel: "Forecasting", name: "Financial Reports", description: "Daily P&L, food cost, spending and budgets, and sales trends.", kind: "page", keywords: ["p&l", "food cost", "budgets", "trends"] },
  { id: "timesheet.clock", parent: "timesheet.clock", parentLabel: "Timesheet", name: "Time Clock", description: "Clock in and out, breaks, and who is on shift right now.", kind: "page", keywords: ["clock in", "shift", "attendance"] },
  { id: "timesheet.schedule", parent: "timesheet.schedule", parentLabel: "Timesheet", name: "Schedule", description: "Weekly shift schedule by team member and station.", kind: "page", keywords: ["shifts", "rota", "planning"] },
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
