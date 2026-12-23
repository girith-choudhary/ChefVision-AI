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
              ? "text-scale-125 mx-auto flex min-w-0 max-w-full items-center justify-center gap-2 text-left font-display text-app tracking-tight text-app-fg outline-none transition-colors hover:text-app-muted"
              : "flex h-9 shrink-0 items-center gap-2 rounded-full bg-app-panel px-3 text-sm font-semibold text-app-muted outline-none transition-colors hover:bg-app-hover hover:text-app-fg focus-visible:outline-none focus-visible:ring-0"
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
                ? "size-5 shrink-0 text-app-subtle"
                : "size-4 text-app-subtle"
            }
          />
        </button>
      </DropdownMenuTrigger>
      <DropdownMenuContent
        align="center"
        id={instanceId ? `${instanceId}-content` : undefined}
        className="text-scale-125 z-[110] flex max-h-72 w-fit min-w-44 flex-col gap-0.5 overflow-y-auto border-0 bg-app-panel p-1 font-display tracking-tight text-app-fg shadow-lg shadow-black/5 dark:shadow-black/30"
        side="bottom"
        sideOffset={8}
      >
        <DropdownMenuRadioGroup value={value} onValueChange={onChange}>
          {options.map((option) => (
          <DropdownMenuRadioItem
              className={`flex items-center rounded-lg py-1 px-3 text-left focus:bg-app-hover focus:text-app-fg [&>span:first-child]:hidden ${
              option.value === value
                ? "bg-app-hover text-app-fg"
                : "text-app-muted"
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
      {variant === "title" && onMenuToggle ? (
        <button
          aria-expanded={menuOpen}
          aria-label="Toggle session menu"
        className="absolute left-0 top-1/2 flex size-8 -translate-y-1/2 items-center justify-center rounded-full text-app-subtle transition-colors hover:bg-app-hover hover:text-app-fg focus-visible:outline-none focus-visible:ring-0"
          onClick={onMenuToggle}
          type="button"
        >
          <Menu className="size-6 sm:size-7" />
        </button>
      ) : null}
    </>
  );
}
