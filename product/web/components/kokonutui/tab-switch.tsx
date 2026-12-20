"use client";

import { motion } from "motion/react";
import { cn } from "@/lib/utils";

type TabSwitchOption<T extends string> = {
  label: string;
  value: T;
};

type TabSwitchProps<T extends string> = {
  id: string;
  options: TabSwitchOption<T>[];
  value: T;
  onChange: (value: T) => void;
};

export function TabSwitch<T extends string>({
  id,
  options,
  value,
  onChange,
}: TabSwitchProps<T>) {
  return (
    <div
      className={cn(
        "inline-flex items-center gap-1 rounded-full bg-app-hover p-1",
        "dark:bg-app-bg"
      )}
    >
      {options.map((option) => {
        const active = option.value === value;

        return (
          <button
            aria-label={option.label}
            aria-pressed={active}
            className="relative flex h-7 flex-1 items-center justify-center whitespace-nowrap rounded-full px-3 text-xs font-medium transition-colors"
            key={option.value}
            onClick={() => onChange(option.value)}
            type="button"
          >
            {active && (
              <motion.span
                className={cn(
                  "absolute inset-0 rounded-full bg-app-elevated shadow-sm dark:bg-app-fg"
                )}
                layoutId={`${id}-active-tab`}
                transition={{ duration: 0.2, ease: "easeOut" }}
              />
            )}
            <span
              className={cn(
                "relative z-10",
                active
                  ? "text-app-fg dark:text-app-bg"
                  : "text-app-muted"
              )}
            >
              {option.label}
            </span>
          </button>
        );
      })}
    </div>
  );
}
