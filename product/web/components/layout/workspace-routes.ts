import type { NavId } from "./workspace.data";

export const routeSegmentsByNavId: Record<NavId, string> = {
  home: "",
  "inventory.stock": "inventory-stock",
  "inventory.checklist": "inventory-checklist",
  "inventory.equipment": "inventory-equipment",
  "accounting.invoices": "invoices",
  "accounting.purchases": "purchases",
  "accounting.labor": "labor",
  "menu.items": "menu-items",
  "menu.cost": "menu-cost",
  "forecasting.reports": "financial-reports",
  "timesheet.clock": "time-clock",
  "timesheet.schedule": "schedule",
  "data.db": "data-db",
  "data.traces": "traces",
  "data.uptime": "uptime",
  "data.engine": "engine",
  "settings.users": "users",
  "settings.permissions": "permissions",
};

export const navIdsByRouteSegment = Object.fromEntries(
  Object.entries(routeSegmentsByNavId).map(([navId, segment]) => [segment, navId as NavId])
) as Record<string, NavId>;
