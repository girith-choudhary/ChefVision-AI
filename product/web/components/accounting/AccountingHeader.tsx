"use client";

import { TabSwitch } from "@/components/kokonutui/tab-switch";

export type AccountingMode = "sales" | "expenses";
export type AccountingView = "overview" | "receipts" | "documents";

const modeOptions = [
  { label: "Sales", value: "sales" as const },
  { label: "Expenses", value: "expenses" as const },
];

const viewOptions: Record<
  AccountingMode,
  Array<{ label: string; value: AccountingView }>
> = {
  sales: [
    { label: "Overview", value: "overview" },
    { label: "Receipts", value: "receipts" },
  ],
  expenses: [
    { label: "Overview", value: "overview" },
    { label: "Documents", value: "documents" },
  ],
};

export default function AccountingHeader({
  mode,
  onModeChange,
  view,
  onViewChange,
}: {
  mode: AccountingMode;
  onModeChange: (mode: AccountingMode) => void;
  view: AccountingView;
  onViewChange: (view: AccountingView) => void;
}) {
  return (
    <header className="rounded-2xl bg-app-panel px-4 py-3 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <TabSwitch id="accounting-mode" onChange={onModeChange} options={modeOptions} value={mode} />
        <TabSwitch
          id={`accounting-view-${mode}`}
          key={mode}
          onChange={onViewChange}
          options={viewOptions[mode]}
          value={view}
        />
      </div>
    </header>
  );
}
