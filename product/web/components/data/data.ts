/**
 * Mock database catalog shaped like the future data-service response:
 * one entry per table — columns with Postgres types, and raw records.
 * Swap `dbTables` for a fetch of GET /api/db/tables once wired.
 */

export type DbColumn = { name: string; type: string; nullable?: boolean };

export type DbTable = {
  name: string;
  columns: DbColumn[];
  rows: Record<string, string | number | null>[];
};

export const dbTables: DbTable[] = [
  {
    name: "inventory_items",
    columns: [
      { name: "id", type: "uuid" },
      { name: "name", type: "text" },
      { name: "category", type: "text" },
      { name: "location", type: "text" },
      { name: "quantity", type: "numeric" },
      { name: "unit", type: "text" },
      { name: "par_level", type: "numeric" },
      { name: "unit_cost", type: "numeric" },
      { name: "updated_at", type: "timestamptz" },
    ],
    rows: [
      { id: "a1f0…", name: "Chicken Breast", category: "Protein", location: "Walk-in cooler", quantity: 12, unit: "lb", par_level: 40, unit_cost: 6.2, updated_at: "2026-11-29 18:04" },
      { id: "b2e1…", name: "Red Snapper Fillet", category: "Seafood", location: "Walk-in cooler", quantity: 8, unit: "lb", par_level: 25, unit_cost: 13.0, updated_at: "2026-11-29 18:04" },
      { id: "c3d2…", name: "Roma Tomato", category: "Produce", location: "Walk-in cooler", quantity: 34, unit: "lb", par_level: 50, unit_cost: 3.68, updated_at: "2026-11-29 17:40" },
      { id: "d4c3…", name: "Heavy Cream", category: "Dairy", location: "Walk-in cooler", quantity: 4, unit: "qt", par_level: 12, unit_cost: 3.95, updated_at: "2026-11-29 17:40" },
      { id: "e5b4…", name: "All-Purpose Flour", category: "Dry goods", location: "Dry storage", quantity: 45, unit: "lb", par_level: 50, unit_cost: 0.55, updated_at: "2026-11-28 22:10" },
      { id: "f6a5…", name: "Espresso Beans", category: "Beverage", location: "Bar", quantity: 6.5, unit: "kg", par_level: 8, unit_cost: 14.8, updated_at: "2026-11-28 22:10" },
    ],
  },
  {
    name: "invoices",
    columns: [
      { name: "id", type: "uuid" },
      { name: "invoice_number", type: "text" },
      { name: "supplier", type: "text" },
      { name: "invoice_date", type: "date" },
      { name: "total", type: "numeric" },
      { name: "status", type: "text" },
      { name: "source", type: "text" },
    ],
    rows: [
      { id: "inv-01", invoice_number: "INV-8841", supplier: "Premium Meats Co.", invoice_date: "2026-11-10", total: 1284.5, status: "Published", source: "Photo" },
      { id: "inv-02", invoice_number: "INV-8838", supplier: "Sunrise Produce", invoice_date: "2026-11-09", total: 486.2, status: "Published", source: "Email" },
      { id: "inv-03", invoice_number: "INV-8835", supplier: "ChefWarehouse", invoice_date: "2026-11-07", total: 942.75, status: "Published", source: "PDF" },
      { id: "inv-04", invoice_number: "INV-8829", supplier: "Roast & Co.", invoice_date: "2026-11-03", total: 214.0, status: "Needs review", source: "Photo" },
    ],
  },
  {
    name: "stock_movements",
    columns: [
      { name: "id", type: "uuid" },
      { name: "item_id", type: "uuid" },
      { name: "kind", type: "text" },
      { name: "quantity", type: "numeric" },
      { name: "unit_cost", type: "numeric" },
      { name: "reason", type: "text", nullable: true },
      { name: "created_at", type: "timestamptz" },
    ],
    rows: [
      { id: "m-901", item_id: "a1f0…", kind: "receive", quantity: 40, unit_cost: 6.2, reason: null, created_at: "2026-11-10 09:12" },
      { id: "m-902", item_id: "a1f0…", kind: "deplete", quantity: -18, unit_cost: 6.2, reason: null, created_at: "2026-11-12 21:30" },
      { id: "m-903", item_id: "d4c3…", kind: "waste", quantity: -1.5, unit_cost: 3.95, reason: "spoilage", created_at: "2026-11-13 08:02" },
      { id: "m-904", item_id: "c3d2…", kind: "deplete", quantity: -16, unit_cost: 3.68, reason: null, created_at: "2026-11-14 22:05" },
      { id: "m-905", item_id: "e5b4…", kind: "count_adjust", quantity: 2, unit_cost: 0.55, reason: "count variance", created_at: "2026-11-15 23:00" },
      { id: "m-906", item_id: "f6a5…", kind: "deplete", quantity: -1.5, unit_cost: 14.8, reason: null, created_at: "2026-11-16 20:44" },
    ],
  },
  {
    name: "recipes",
    columns: [
      { name: "id", type: "uuid" },
      { name: "name", type: "text" },
      { name: "type", type: "text" },
      { name: "station", type: "text" },
      { name: "portions", type: "int" },
      { name: "menu_price", type: "numeric", nullable: true },
    ],
    rows: [
      { id: "r-01", name: "Truffle Mushroom Risotto", type: "finished", station: "Hot line", portions: 1, menu_price: 14.0 },
      { id: "r-02", name: "Chipotle Mayo", type: "prep", station: "Prep", portions: 40, menu_price: null },
      { id: "r-03", name: "Seared Snapper Tacos", type: "finished", station: "Hot line", portions: 2, menu_price: 16.5 },
      { id: "r-04", name: "Pico de Gallo", type: "prep", station: "Prep", portions: 16, menu_price: null },
    ],
  },
];
