"use client";

import { useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { TabSwitch } from "@/components/kokonutui/tab-switch";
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

const tabOptions = [
  { label: "Sales", value: "sales" as const },
  { label: "Expenses", value: "expenses" as const },
];

const timeRangeOptions: Array<{ label: string; value: TimeRange }> = [
  { label: "This week", value: "week" },
  { label: "This month", value: "month" },
  { label: "This quarter", value: "quarter" },
  { label: "This year", value: "year" },
];

export default function SalesExpensesUi() {
  const [mode, setMode] = useState<Mode>("sales");
  const [timeRange, setTimeRange] = useState<TimeRange>("week");
  const data = modeData[mode];
  const mix = data.mixByRange[timeRange];
  const activeTimeRange = timeRangeOptions.find((option) => option.value === timeRange);

  return (
    <div className="px-4 pb-4">
      <div className="rounded-2xl border border-slate-200 bg-surface p-4">
        <div className="flex items-center justify-between">
          <TabSwitch id="accounting-performance" onChange={setMode} options={tabOptions} value={mode} />
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <button
                className="flex h-8 items-center gap-1.5 rounded-full bg-white px-2.5 text-xs font-semibold text-slate-600 ring-1 ring-slate-200 transition-colors hover:bg-slate-50 hover:text-slate-900"
                type="button"
              >
                {activeTimeRange?.label}
                <ChevronDown aria-hidden="true" className="size-3.5 text-slate-400" />
              </button>
            </DropdownMenuTrigger>
            <DropdownMenuContent
              align="end"
              className="z-[110] w-40 border-slate-200 bg-white p-1 ring-1 ring-slate-200"
              side="bottom"
              sideOffset={6}
            >
              <DropdownMenuRadioGroup onValueChange={(value) => setTimeRange(value as TimeRange)} value={timeRange}>
                {timeRangeOptions.map((option) => (
                  <DropdownMenuRadioItem
                    className="rounded-md px-2 py-1 text-xs font-medium text-slate-700 focus:bg-slate-100 focus:text-slate-900"
                    key={option.value}
                    value={option.value}
                  >
                    {option.label}
                  </DropdownMenuRadioItem>
                ))}
              </DropdownMenuRadioGroup>
            </DropdownMenuContent>
          </DropdownMenu>
        </div>

        <AnimatePresence initial={false} mode="wait">
          <motion.div
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6 }}
            initial={{ opacity: 0, y: 6 }}
            key={mode}
            transition={{ duration: 0.16, ease: "easeOut" }}
          >
            <div className="mt-4 flex justify-center">
              <SpendingRing
                categories={mix}
                title={data.mixLabel}
	                className={mode === "sales" ? "border-0" : undefined}
              />
            </div>
          </motion.div>
        </AnimatePresence>
      </div>
    </div>
  );
}
