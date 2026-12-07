"use client";

import { ArrowDownRight, ArrowLeft, ArrowUpRight } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import type { ReactNode } from "react";
import { cn } from "@/lib/utils";
import { PageHeader } from "../../shared/ui";
import type { AccountingStatus, AccountingTone } from "./data";

export const money = (value: number | null | undefined, fractionDigits = 0) =>
  (value ?? 0).toLocaleString("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: fractionDigits,
    maximumFractionDigits: fractionDigits,
  });

export const percent = (value: number | null | undefined, fractionDigits = 0) =>
  `${(value ?? 0).toLocaleString("en-US", { minimumFractionDigits: fractionDigits, maximumFractionDigits: fractionDigits })}%`;

const statusTones: Record<AccountingStatus, AccountingTone> = {
  "Needs review": "amber",
  Approved: "indigo",
  Published: "emerald",
  Paid: "emerald",
  Received: "sky",
  Pending: "amber",
  Scheduled: "sky",
  Partial: "amber",
  Sent: "indigo",
  Connected: "emerald",
};

const toneClasses: Record<AccountingTone, string> = {
  emerald: "bg-emerald-50 text-emerald-700",
  indigo: "bg-indigo-50 text-indigo-700",
  sky: "bg-sky-50 text-sky-700",
  amber: "bg-amber-50 text-amber-700",
  rose: "bg-rose-50 text-rose-700",
  slate: "bg-slate-100 text-slate-600",
};

const barTones: Record<AccountingTone, string> = {
  emerald: "bg-emerald-500",
  indigo: "bg-indigo-500",
  sky: "bg-sky-500",
  amber: "bg-amber-500",
  rose: "bg-rose-500",
  slate: "bg-slate-500",
};

export function AccountingHeader({
  title,
  action,
}: {
  title: string;
  action?: ReactNode;
}) {
  return <PageHeader action={action} title={title} />;
}

export function MetricTile({
  label,
  value,
  detail,
  tone = "slate",
}: {
  label: string;
  value: string;
  detail?: string;
  tone?: AccountingTone;
}) {
  return (
    <article className="min-w-0 rounded-xl border border-slate-100 bg-surface p-3.5">
      <p className="truncate text-[11px] text-slate-500">{label}</p>
      <p className="mt-1.5 truncate text-lg font-semibold tabular-nums text-slate-900 sm:text-xl">{value}</p>
      {detail ? (
        <p className={cn("mt-1.5 truncate text-[11px] font-medium", tone === "rose" ? "text-rose-600" : tone === "emerald" ? "text-emerald-600" : "text-slate-400")}>
          {detail}
        </p>
      ) : null}
    </article>
  );
}

export function Panel({
  title,
  action,
  children,
  className,
  contentClassName,
}: {
  title: string;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
  contentClassName?: string;
}) {
  return (
    <section className={cn("min-w-0 overflow-hidden rounded-xl border border-slate-100 bg-surface", className)}>
      <div className="flex min-h-11 items-center justify-between gap-3 border-b border-slate-100 px-4">
        <h2 className="truncate text-sm font-semibold text-slate-900">{title}</h2>
        {action ? <div className="flex shrink-0 items-center gap-1.5">{action}</div> : null}
      </div>
      <div className={contentClassName}>{children}</div>
    </section>
  );
}

export function StatusChip({ label }: { label: AccountingStatus }) {
  return (
    <span className={cn("inline-flex rounded px-2 py-0.5 text-[10px] font-semibold", toneClasses[statusTones[label]])}>
      {label}
    </span>
  );
}

export function PriceChange({ change }: { change: number }) {
  const tone = change > 0 ? "text-rose-600" : change < 0 ? "text-emerald-600" : "text-slate-400";
  const Icon = change > 0 ? ArrowUpRight : ArrowDownRight;

  return (
    <span className={cn("inline-flex items-center gap-0.5 font-semibold tabular-nums", tone)}>
      {change === 0 ? "0%" : <Icon className="size-3" />}
      {change === 0 ? null : `${Math.abs(change)}%`}
    </span>
  );
}

export function Progress({ value, tone = "emerald" }: { value: number; tone?: AccountingTone }) {
  return (
    <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
      <div className={cn("h-full rounded-full", barTones[tone])} style={{ width: `${Math.min(100, Math.max(0, value))}%` }} />
    </div>
  );
}

export function MiniBars({ values }: { values: number[] }) {
  const max = Math.max(...values);

  return (
    <div className="flex h-8 items-end gap-1" aria-label="Price trend">
      {values.map((value, index) => (
        <div
          key={`${value}-${index}`}
          className="w-1.5 rounded-sm bg-slate-300"
          style={{ height: `${Math.max(12, (value / max) * 100)}%` }}
        />
      ))}
    </div>
  );
}

export function AccountingButton({
  children,
  onClick,
  variant = "secondary",
}: {
  children: ReactNode;
  onClick?: () => void;
  variant?: "primary" | "secondary";
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={cn(
        "inline-flex h-8 items-center gap-1.5 rounded-lg px-3 text-xs font-semibold transition-colors",
        variant === "primary" ? "bg-slate-900 text-white hover:bg-slate-800" : "border border-slate-200 bg-white text-slate-700 hover:bg-slate-50",
      )}
    >
      {children}
    </button>
  );
}

export function DetailShell({
  label,
  onClose,
  children,
}: {
  label: string;
  onClose: () => void;
  children: ReactNode;
}) {
  const push = { type: "spring", duration: 0.28, bounce: 0 } as const;

  return (
    <AnimatePresence initial={false}>
      <motion.section
        key="detail"
        aria-label={label}
        animate={{ x: 0, opacity: 1 }}
        className="overflow-y-auto bg-surface p-4 sm:p-5"
        exit={{ opacity: 0 }}
        initial={{ opacity: 0 }}
        transition={push}
      >
        <button
          type="button"
          onClick={onClose}
          className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-slate-200 px-3 text-xs font-semibold text-slate-700 transition-colors hover:bg-slate-50"
        >
          <ArrowLeft className="size-3.5" />
          Back
        </button>
        {children}
      </motion.section>
    </AnimatePresence>
  );
}

export function Field({ label, value }: { label: string; value: string }) {
  return (
    <div className="min-w-0 rounded-lg bg-slate-50 p-3">
      <p className="truncate text-[11px] text-slate-500">{label}</p>
      <p className="mt-1 truncate text-sm font-medium text-slate-900">{value}</p>
    </div>
  );
}

export function Tabs<T extends string>({
  items,
  value,
  onChange,
}: {
  items: Array<{ id: T; label: string; count?: number }>;
  value: T;
  onChange: (value: T) => void;
}) {
  return (
    <div className="flex w-full gap-1 overflow-x-auto rounded-lg bg-slate-50 p-1" role="tablist">
      {items.map((item) => (
        <button
          key={item.id}
          type="button"
          role="tab"
          aria-selected={value === item.id}
          onClick={() => onChange(item.id)}
          className={cn(
            "inline-flex h-8 shrink-0 items-center gap-1.5 rounded-md px-3 text-xs font-semibold transition-colors",
            value === item.id ? "bg-white text-slate-900" : "text-slate-500 hover:text-slate-900",
          )}
        >
          {item.label}
          {item.count !== undefined ? <span className="tabular-nums text-slate-400">{item.count}</span> : null}
        </button>
      ))}
    </div>
  );
}
