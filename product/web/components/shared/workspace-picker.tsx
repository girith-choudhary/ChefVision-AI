"use client";

import { ChevronsUpDown } from "lucide-react";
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

export function WorkspacePicker({
  instanceId,
  options,
  value,
  onChange,
  variant = "button",
}: {
  instanceId?: string;
  options: WorkspacePickerOption[];
  value: string;
  onChange: (value: string) => void;
  variant?: "button" | "title";
}) {
  const current = options.find((option) => option.value === value);

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <button
          aria-label="Switch workspace view"
          id={instanceId ? `${instanceId}-trigger` : undefined}
          className={
            variant === "title"
              ? "flex min-w-0 items-center gap-2 text-left font-display text-xl tracking-tight text-slate-900 outline-none transition-colors hover:text-slate-700 sm:text-2xl"
              : "flex h-9 shrink-0 items-center gap-2 rounded-full bg-white px-3 text-sm font-semibold text-slate-600 outline-none transition-colors hover:bg-slate-50 hover:text-slate-900 focus-visible:outline-none focus-visible:ring-0"
          }
          type="button"
        >
          <span className={variant === "title" ? "truncate" : "max-w-32 truncate"}>
            {current?.label ?? "Home"}
          </span>
          <ChevronsUpDown
            aria-hidden="true"
            className={variant === "title" ? "size-5 text-slate-400" : "size-4 text-slate-400"}
          />
        </button>
      </DropdownMenuTrigger>
      <DropdownMenuContent
        align="start"
        id={instanceId ? `${instanceId}-content` : undefined}
        className="z-[110] flex max-h-80 w-72 flex-col gap-1 overflow-y-auto border-0 bg-white p-1.5 font-display text-xl tracking-tight text-slate-900 sm:text-2xl"
        side="bottom"
        sideOffset={8}
      >
        <DropdownMenuRadioGroup value={value} onValueChange={onChange}>
          {options.map((option) => (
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
              <span className="min-w-0 flex-1 truncate text-left text-xl tracking-tight sm:text-2xl">
              {option.label}
            </span>
          </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
