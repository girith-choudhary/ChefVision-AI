"use client";

import { motion } from "motion/react";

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
    <div className="inline-flex items-center gap-1 rounded-full bg-slate-100 p-1">
      {options.map((option) => {
        const active = option.value === value;

        return (
          <button
            aria-label={option.label}
            aria-pressed={active}
            className="relative flex h-7 items-center rounded-full px-3 text-xs font-medium transition-colors"
            key={option.value}
            onClick={() => onChange(option.value)}
            type="button"
          >
            {active && (
              <motion.span
                className="absolute inset-0 rounded-full bg-white shadow-sm"
                layoutId={`${id}-active-tab`}
                transition={{ duration: 0.2, ease: "easeOut" }}
              />
            )}
            <span className={`relative z-10 ${active ? "text-slate-900" : "text-slate-500"}`}>
              {option.label}
            </span>
          </button>
        );
      })}
    </div>
  );
}
