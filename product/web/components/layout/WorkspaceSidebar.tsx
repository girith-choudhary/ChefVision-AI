"use client";

import {
  Activity,
  Bot,
  Calculator,
  ChevronsLeft,
  ChevronsRight,
  LayoutGrid,
  Package,
  Settings,
  UtensilsCrossed,
  type LucideIcon,
} from "lucide-react";

import type { WorkspacePickerOption } from "../shared/workspace-picker";

const optionIcons: Record<string, LucideIcon> = {
  all: LayoutGrid,
  agents: Bot,
  inventory: Package,
  accounting: Calculator,
  "menu.items": UtensilsCrossed,
  "data.traces": Activity,
  settings: Settings,
};

export function WorkspaceSidebar({
  options,
  value,
  onChange,
  collapsed,
  onToggle,
}: {
  options: WorkspacePickerOption[];
  value: string;
  onChange: (value: string) => void;
  collapsed: boolean;
  onToggle: () => void;
}) {
  const pinnedOptions = options.filter((option) => option.group === "Settings");
  const navOptions = options.filter((option) => option.group !== "Settings");
  const groups = navOptions.reduce<
    Array<{ name: string; options: WorkspacePickerOption[] }>
  >((acc, option) => {
    const group = acc.find((entry) => entry.name === option.group);
    if (group) group.options.push(option);
    else acc.push({ name: option.group, options: [option] });
    return acc;
  }, []);

  const renderOption = (option: WorkspacePickerOption) => {
    const Icon = optionIcons[option.value] ?? LayoutGrid;
    const active = option.value === value;

    return (
      <button
        aria-current={active ? "page" : undefined}
        className={`flex h-10 items-center gap-3 rounded-xl font-display text-sm font-medium tracking-tight outline-none transition-colors focus-visible:ring-2 focus-visible:ring-app-ring ${
          collapsed ? "justify-center px-0" : "px-3"
        } ${
          active
            ? "bg-app-hover font-semibold text-app-fg"
            : "text-app-muted hover:bg-app-hover hover:text-app-fg"
        }`}
        key={option.value}
        onClick={() => onChange(option.value)}
        title={collapsed ? option.label : undefined}
        type="button"
      >
        <Icon className="size-5 shrink-0" />
        {collapsed ? (
          <span className="sr-only">{option.label}</span>
        ) : (
          <span className="truncate">{option.label}</span>
        )}
      </button>
    );
  };

  return (
    <aside
      aria-label="Workspace navigation"
      className={`hidden shrink-0 flex-col border-r border-app-border bg-app-bg py-4 transition-[width] duration-200 ease-out md:flex ${
        collapsed ? "w-[4.75rem] px-2" : "w-64 px-3"
      }`}
    >
      <div
        className={`flex items-center pb-2 ${
          collapsed ? "justify-center" : "justify-between pl-2"
        }`}
      >
        {collapsed ? null : (
          <span className="text-scale-110 truncate font-display font-semibold tracking-tight text-app-fg">
            ChefVision
          </span>
        )}
        <button
          aria-expanded={!collapsed}
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          className="flex size-8 shrink-0 items-center justify-center rounded-full text-app-subtle transition-colors hover:bg-app-hover hover:text-app-fg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-app-ring"
          onClick={onToggle}
          type="button"
        >
          {collapsed ? (
            <ChevronsRight className="size-5" />
          ) : (
            <ChevronsLeft className="size-5" />
          )}
        </button>
      </div>

      <nav className="app-scrollbar flex min-h-0 flex-1 flex-col gap-2 overflow-y-auto pt-2">
        {groups.map((group) => (
          <div className="flex flex-col gap-0.5" key={group.name}>
            {collapsed ? (
              <div className="mx-2 mb-1 border-t border-app-border" />
            ) : (
              <p className="px-3 pb-1 pt-2 font-display text-xs font-semibold uppercase tracking-wider text-app-subtle">
                {group.name}
              </p>
            )}
            {group.options.map(renderOption)}
          </div>
        ))}
      </nav>
      {pinnedOptions.length > 0 ? (
        <div className="mt-2 flex flex-col gap-0.5 border-t border-app-border pt-2">
          {pinnedOptions.map(renderOption)}
        </div>
      ) : null}
    </aside>
  );
}
