import type { NavId } from "./workspace.data";

export const routeSegmentsByNavId: Record<NavId, string> = {
  home: "",
  agents: "agents",
  inventory: "inventory",
  "inventory.checklist": "inventory-checklist",
  checklists: "checklists",
  accounting: "accounting",
  "menu.items": "menu-items",
  "menu.cost": "menu-cost",
  "forecasting.reports": "financial-reports",
  "data.db": "data-db",
  "data.traces": "traces",
  "data.uptime": "uptime",
  "data.engine": "engine",
  settings: "settings",
  "settings.users": "users",
  "settings.permissions": "permissions",
};

export const navIdsByRouteSegment = Object.fromEntries(
  Object.entries(routeSegmentsByNavId).map(([navId, segment]) => [segment, navId as NavId])
) as Record<string, NavId>;
