"use client";

import { ChevronsUpDown, Menu } from "lucide-react";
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
  menuOpen,
  onMenuToggle,
  titleOverride,
  variant = "button",
}: {
  instanceId?: string;
  options: WorkspacePickerOption[];
  value: string;
  onChange: (value: string) => void;
  variant?: "button" | "title";
  menuOpen?: boolean;
  onMenuToggle?: () => void;
  titleOverride?: string;
}) {
  const current = options.find((option) => option.value === value);

  return (
    <>
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <button
          aria-label="Switch workspace view"
          id={instanceId ? `${instanceId}-trigger` : undefined}
          className={
            variant === "title"
              ? "text-scale-125 mx-auto flex min-w-0 max-w-full items-center justify-center gap-2 text-left font-display text-app tracking-tight text-slate-900 outline-none transition-colors hover:text-slate-700 dark:text-white dark:hover:text-white/80"
              : "flex h-9 shrink-0 items-center gap-2 rounded-full bg-white px-3 text-sm font-semibold text-slate-600 outline-none transition-colors hover:bg-slate-50 hover:text-slate-900 focus-visible:outline-none focus-visible:ring-0"
          }
          type="button"
        >
          {variant === "title" ? (
            <span className="block min-w-0 max-w-[min(60vw,28rem)] truncate text-center">
              {titleOverride ?? current?.label ?? "Home"}
            </span>
          ) : (
            <span className="max-w-32 truncate">{current?.label ?? "Home"}</span>
          )}
          <ChevronsUpDown
            aria-hidden="true"
            className={
              variant === "title"
                ? "size-5 shrink-0 text-slate-400 dark:text-white/60"
                : "size-4 text-slate-400"
            }
          />
        </button>
      </DropdownMenuTrigger>
      <DropdownMenuContent
        align="center"
        id={instanceId ? `${instanceId}-content` : undefined}
        className="text-scale-125 z-[110] flex max-h-72 w-fit min-w-44 flex-col gap-0.5 overflow-y-auto border-0 bg-white p-1 font-display tracking-tight text-slate-900 shadow-lg shadow-slate-900/5 dark:bg-zinc-900 dark:text-white dark:shadow-black/30"
        side="bottom"
        sideOffset={8}
      >
        <DropdownMenuRadioGroup value={value} onValueChange={onChange}>
          {options.map((option) => (
          <DropdownMenuRadioItem
              className={`flex items-center rounded-lg py-1 px-3 text-left focus:bg-slate-100 focus:text-slate-900 dark:focus:bg-white/10 dark:focus:text-white [&>span:first-child]:hidden ${
              option.value === value
                ? "bg-slate-100 text-slate-900 dark:bg-white/10 dark:text-white"
                : "text-slate-700 dark:text-zinc-300"
            }`}
            key={option.value}
            onSelect={() => onChange(option.value)}
            value={option.value}
          >
              <span className="min-w-0 truncate text-left text-[1.25rem] tracking-tight">
              {option.label}
            </span>
          </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>
      </DropdownMenuContent>
    </DropdownMenu>
      {variant === "title" ? (
        <button
          aria-expanded={menuOpen}
          aria-label="Toggle session menu"
        className="absolute left-0 top-1/2 flex size-8 -translate-y-1/2 items-center justify-center rounded-full text-slate-400 transition-colors hover:bg-slate-100 hover:text-slate-700 focus-visible:outline-none focus-visible:ring-0 dark:text-white/60 dark:hover:bg-white/10 dark:hover:text-white"
          onClick={onMenuToggle}
          type="button"
        >
          <Menu className="size-6 sm:size-7" />
        </button>
      ) : null}
    </>
  );
}
