"use client";

import {
  Boxes,
  ChevronsUpDown,
  Database,
  ReceiptText,
  Shield,
  Sparkles,
  TrendingUp,
  Utensils,
  type LucideIcon,
} from "lucide-react";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

export type WorkspacePickerOption = {
  value: string;
  label: string;
  group: string;
};

const groupIcons: Record<string, LucideIcon> = {
  Workspace: Sparkles,
  Inventory: Boxes,
  Accounting: ReceiptText,
  Menu: Utensils,
  Forecasting: TrendingUp,
  Data: Database,
  Settings: Shield,
};

export function WorkspacePicker({
  instanceId,
  options,
  value,
  onChange,
}: {
  instanceId?: string;
  options: WorkspacePickerOption[];
  value: string;
  onChange: (value: string) => void;
}) {
  const current = options.find((option) => option.value === value);

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <button
          aria-label="Switch workspace view"
          id={instanceId ? `${instanceId}-trigger` : undefined}
          className="flex h-9 shrink-0 items-center gap-2 rounded-full bg-white px-3 text-sm font-semibold text-slate-600 ring-1 ring-black/10 transition-colors hover:bg-slate-50 hover:text-slate-900"
          type="button"
        >
          <span className="max-w-32 truncate">{current?.label ?? "Home"}</span>
          <ChevronsUpDown aria-hidden="true" className="size-4 text-slate-400" />
        </button>
      </DropdownMenuTrigger>
      <DropdownMenuContent
        align="start"
        id={instanceId ? `${instanceId}-content` : undefined}
        className="z-[110] flex max-h-80 w-56 flex-col gap-1 overflow-y-auto border-slate-200 bg-white p-1.5 text-slate-900 ring-1 ring-slate-200"
        side="top"
        sideOffset={8}
      >
        {options.map((option) => {
          const Icon = groupIcons[option.group] ?? Sparkles;
          return (
          <DropdownMenuRadioItem
              className={`flex items-center gap-2 rounded-lg py-2 px-2 text-left focus:bg-slate-100 focus:text-slate-900 [&>span:first-child]:hidden ${
              option.value === value
                ? "bg-slate-100 text-slate-900"
                : "text-slate-700"
            }`}
            key={option.value}
            onSelect={() => onChange(option.value)}
            value={option.value}
          >
              <Icon aria-hidden="true" className="size-4 shrink-0 text-slate-400" />
              <span className="min-w-0 flex-1 truncate text-left text-sm font-semibold text-slate-700">
              {option.label}
            </span>
          </DropdownMenuRadioItem>
          );
        })}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
