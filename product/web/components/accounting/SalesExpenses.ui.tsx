"use client";

import { useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { ChevronDown } from "lucide-react";
import SpendingRing, {
  type SpendingCategory,
} from "@/components/kokonutui/spending-ring";
import AccountingHeader, {
  type AccountingMode,
  type AccountingView,
} from "./AccountingHeader";
import InvoiceListUi from "./InvoiceList.ui";

type TimeRange = "week" | "month" | "quarter" | "year";

type Mode = "sales" | "expenses";

const modeData: Record<
  Mode,
  {
    mixLabel: string;
    mixByRange: Record<TimeRange, SpendingCategory[]>;
  }
> = {
  sales: {
    mixLabel: "Revenue mix",
    mixByRange: {
      week: [
        { name: "Dine-in", amount: 8842, stroke: "stroke-sky-500", dot: "bg-sky-500" },
        { name: "Takeout", amount: 5894, stroke: "stroke-emerald-500", dot: "bg-emerald-500" },
        { name: "Catering", amount: 3684, stroke: "stroke-rose-500", dot: "bg-rose-500" },
      ],
      month: [
        { name: "Dine-in", amount: 38220, stroke: "stroke-sky-500", dot: "bg-sky-500" },
        { name: "Takeout", amount: 27410, stroke: "stroke-emerald-500", dot: "bg-emerald-500" },
        { name: "Catering", amount: 17460, stroke: "stroke-rose-500", dot: "bg-rose-500" },
      ],
      quarter: [
        { name: "Dine-in", amount: 121540, stroke: "stroke-sky-500", dot: "bg-sky-500" },
        { name: "Takeout", amount: 96720, stroke: "stroke-emerald-500", dot: "bg-emerald-500" },
        { name: "Catering", amount: 58040, stroke: "stroke-rose-500", dot: "bg-rose-500" },
      ],
      year: [
        { name: "Dine-in", amount: 492180, stroke: "stroke-sky-500", dot: "bg-sky-500" },
        { name: "Takeout", amount: 433600, stroke: "stroke-emerald-500", dot: "bg-emerald-500" },
        { name: "Catering", amount: 246020, stroke: "stroke-rose-500", dot: "bg-rose-500" },
      ],
    },
  },
  expenses: {
    mixLabel: "Spend mix",
    mixByRange: {
      week: [
        { name: "Labor", amount: 4240, stroke: "stroke-sky-500", dot: "bg-sky-500" },
        { name: "Food", amount: 3860, stroke: "stroke-emerald-500", dot: "bg-emerald-500" },
        { name: "Supplies", amount: 1775, stroke: "stroke-rose-500", dot: "bg-rose-500" },
      ],
      month: [
        { name: "Labor", amount: 18620, stroke: "stroke-sky-500", dot: "bg-sky-500" },
        { name: "Food", amount: 18640, stroke: "stroke-emerald-500", dot: "bg-emerald-500" },
        { name: "Supplies", amount: 8190, stroke: "stroke-rose-500", dot: "bg-rose-500" },
      ],
      quarter: [
        { name: "Labor", amount: 56420, stroke: "stroke-sky-500", dot: "bg-sky-500" },
        { name: "Food", amount: 59250, stroke: "stroke-emerald-500", dot: "bg-emerald-500" },
        { name: "Supplies", amount: 25410, stroke: "stroke-rose-500", dot: "bg-rose-500" },
      ],
      year: [
        { name: "Labor", amount: 231780, stroke: "stroke-sky-500", dot: "bg-sky-500" },
        { name: "Food", amount: 255640, stroke: "stroke-emerald-500", dot: "bg-emerald-500" },
        { name: "Supplies", amount: 107020, stroke: "stroke-rose-500", dot: "bg-rose-500" },
      ],
    },
  },
};

const timeRangeOptions: Array<{ label: string; value: TimeRange }> = [
  { label: "This week", value: "week" },
  { label: "This month", value: "month" },
  { label: "This quarter", value: "quarter" },
  { label: "This year", value: "year" },
];

export default function SalesExpensesUi() {
  const [mode, setMode] = useState<Mode>("sales");
  const [view, setView] = useState<AccountingView>("overview");
  const [timeRange, setTimeRange] = useState<TimeRange>("week");
  const data = modeData[mode];
  const mix = data.mixByRange[timeRange];
  const activeTimeRange = timeRangeOptions.find((option) => option.value === timeRange);
  const handleModeChange = (next: AccountingMode) => {
    setMode(next);
    setView("overview");
  };
  const timeRangePicker = (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <button
          className="flex h-8 items-center gap-1.5 px-1 text-xs font-semibold text-app-muted transition-colors hover:text-app-fg"
          type="button"
        >
          {activeTimeRange?.label}
          <ChevronDown aria-hidden="true" className="size-3.5 text-app-subtle" />
        </button>
      </DropdownMenuTrigger>
      <DropdownMenuContent
        align="end"
        className="z-[110] w-40 border-app-border bg-app-panel p-1 ring-1 ring-app-border"
        side="bottom"
        sideOffset={6}
      >
        <DropdownMenuRadioGroup onValueChange={(value) => setTimeRange(value as TimeRange)} value={timeRange}>
          {timeRangeOptions.map((option) => (
            <DropdownMenuRadioItem
              className="rounded-md px-2 py-1 text-xs font-medium text-app-muted focus:bg-app-hover focus:text-app-fg aria-checked:font-semibold aria-checked:text-app-fg"
              key={option.value}
              value={option.value}
            >
              {option.label}
            </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  );

  return (
    <div className="space-y-3 pb-8">
      <AccountingHeader
        mode={mode}
        onModeChange={handleModeChange}
        onViewChange={setView}
        view={view}
      />

      <AnimatePresence initial={false} mode="wait">
        <motion.div
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -6 }}
          initial={{ opacity: 0, y: 6 }}
          key={`${mode}-${view}`}
          transition={{ duration: 0.16, ease: "easeOut" }}
        >
          {view === "overview" ? (
            <div className="rounded-2xl bg-app-panel p-4">
              <p className="mb-2 ml-5 text-sm font-medium text-app-fg">
                {data.mixLabel}
              </p>
              <SpendingRing
                categories={mix}
                className="max-w-none border-0 shadow-lg dark:bg-app-bg"
                headerAction={timeRangePicker}
                title=""
              />
            </div>
          ) : null}
          {mode === "expenses" && view === "documents" ? <InvoiceListUi /> : null}
        </motion.div>
      </AnimatePresence>
    </div>
  );
}
