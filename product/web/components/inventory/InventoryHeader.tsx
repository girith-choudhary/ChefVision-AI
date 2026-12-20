"use client";

import { TabSwitch } from "@/components/kokonutui/tab-switch";

export type InventoryTab = "stock" | "equipment";
export type InventoryView =
  | "overview"
  | "counts"
  | "documents"
  | "service";

const tabOptions = [
  { label: "Stock", value: "stock" as const },
  { label: "Equipment", value: "equipment" as const },
];

const viewOptions: Record<
  InventoryTab,
  Array<{ label: string; value: InventoryView }>
> = {
  stock: [
    { label: "Overview", value: "overview" },
    { label: "Counts", value: "counts" },
    { label: "Documents", value: "documents" },
  ],
  equipment: [
    { label: "Overview", value: "overview" },
    { label: "Service", value: "service" },
    { label: "Documents", value: "documents" },
  ],
};

export default function InventoryHeader({
  tab,
  onTabChange,
  view,
  onViewChange,
}: {
  tab: InventoryTab;
  onTabChange: (tab: InventoryTab) => void;
  view: InventoryView;
  onViewChange: (view: InventoryView) => void;
}) {
  return (
    <header className="rounded-2xl bg-app-panel px-4 py-3 sm:px-6">
      <div className="flex flex-col items-start gap-2">
        <TabSwitch id="inventory" onChange={onTabChange} options={tabOptions} value={tab} />
        <TabSwitch
          id={`inventory-${tab}`}
          key={tab}
          onChange={onViewChange}
          options={viewOptions[tab]}
          value={view}
        />
      </div>
    </header>
  );
}
