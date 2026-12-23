"use client";

import { Menu } from "lucide-react";

import {
  WorkspacePicker,
  type WorkspacePickerOption,
} from "@/components/shared/workspace-picker";

export function WorkspaceHeader({
  title,
  options,
  value,
  onSelect,
  menuOpen,
  onMenuToggle,
  titleOverride,
  pickerInstanceId,
}: {
  title: string;
  options: WorkspacePickerOption[];
  value: string;
  onSelect: (value: string) => void;
  menuOpen: boolean;
  onMenuToggle: () => void;
  titleOverride?: string;
  pickerInstanceId?: string;
}) {
  return (
    <>
      <div className="md:hidden">
        <WorkspacePicker
          instanceId={pickerInstanceId}
          menuOpen={menuOpen}
          onChange={onSelect}
          onMenuToggle={onMenuToggle}
          options={options}
          titleOverride={titleOverride}
          variant="title"
          value={value}
        />
      </div>
      <div className="hidden min-h-9 w-full items-center gap-2 md:flex">
        <button
          aria-expanded={menuOpen}
          aria-label="Toggle session menu"
          className="flex size-8 shrink-0 items-center justify-center rounded-full text-app-subtle transition-colors hover:bg-app-hover hover:text-app-fg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-app-ring"
          onClick={onMenuToggle}
          type="button"
        >
          <Menu className="size-5" />
        </button>
        <span className="text-scale-125 min-w-0 flex-1 truncate text-center font-display tracking-tight text-app-fg">
          {title}
        </span>
        <span aria-hidden="true" className="size-8 shrink-0" />
      </div>
    </>
  );
}
