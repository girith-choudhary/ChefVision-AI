"use client";

import { ChevronsUpDown } from "lucide-react";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Fragment } from "react";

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
          className="flex h-8 shrink-0 items-center gap-1.5 rounded-full bg-white px-2.5 text-xs font-semibold text-slate-600 ring-1 ring-black/10 transition-colors hover:bg-slate-50 hover:text-slate-900"
          type="button"
        >
          <span className="max-w-28 truncate">{current?.label ?? "Home"}</span>
          <ChevronsUpDown aria-hidden="true" className="size-3.5 text-slate-400" />
        </button>
      </DropdownMenuTrigger>
      <DropdownMenuContent
        align="start"
        id={instanceId ? `${instanceId}-content` : undefined}
        className="grid max-h-72 w-72 grid-cols-2 gap-1 overflow-y-auto border-slate-200 bg-white text-slate-900 ring-1 ring-slate-200"
        side="top"
        sideOffset={8}
      >
        {options.map((option, index) => {
          const previous = options[index - 1];
          const showGroup = option.group !== previous?.group;

          return (
            <Fragment key={option.value}>
              {showGroup ? (
                <DropdownMenuLabel className="col-span-2 px-2 pt-2 pb-1 font-normal text-[11px] text-slate-400">
                  {option.group}
                </DropdownMenuLabel>
              ) : null}
              <DropdownMenuRadioItem
                className={`flex items-center rounded-lg py-1.5 px-2 text-left focus:bg-slate-100 focus:text-slate-900 [&>span:first-child]:hidden ${
                  option.value === value
                    ? "bg-slate-100 text-slate-900"
                    : "text-slate-700"
                }`}
                value={option.value}
                onSelect={() => onChange(option.value)}
              >
                <span className="min-w-0 flex-1 truncate text-left text-xs font-semibold text-slate-700">
                  {option.label}
                </span>
              </DropdownMenuRadioItem>
            </Fragment>
          );
        })}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
