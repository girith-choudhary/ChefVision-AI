import { useEffect, useRef, useState, type ReactNode } from "react";
import { ChevronDown } from "lucide-react";
import { StatusBadge, type Tone } from "../../shared/ui";

const textTones: Record<Tone, string> = {
  emerald: "text-emerald-600",
  indigo: "text-indigo-600",
  sky: "text-sky-600",
  amber: "text-amber-600",
  rose: "text-rose-600",
  slate: "text-slate-900",
};

const barTones: Record<Tone, string> = {
  emerald: "bg-emerald-500",
  indigo: "bg-indigo-500",
  sky: "bg-sky-500",
  amber: "bg-amber-500",
  rose: "bg-rose-500",
  slate: "bg-slate-500",
};

type FilterGroupProps = {
  label: string;
  options: string[];
  value: string;
  onChange: (value: string) => void;
};

export function FilterGroup({ label, options, value, onChange }: FilterGroupProps) {
  return (
    <div role="group" aria-label={label} className="inline-flex overflow-hidden rounded-lg border border-slate-200 bg-surface">
      {options.map((option, index) => (
        <button
          key={option}
          type="button"
          onClick={() => onChange(option)}
          aria-pressed={value === option}
          className={`px-3 py-1.5 text-xs font-semibold outline-none transition-colors hover:bg-slate-50 focus-visible:ring-2 focus-visible:ring-emerald-500/50 ${index > 0 ? "border-l border-slate-200" : ""} ${value === option ? "bg-slate-900 text-white hover:bg-slate-900" : "text-slate-600"}`}
        >
          {option}
        </button>
      ))}
    </div>
  );
}

type MultiSelectColumn = {
  label: string;
  allLabel: string;
  options: string[];
  selected: string[];
  onChange: (selected: string[]) => void;
};

type MultiSelectFilterProps = {
  columns: MultiSelectColumn[];
};

export function MultiSelectFilter({ columns }: MultiSelectFilterProps) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const handler = (event: MouseEvent) => {
      if (ref.current && !ref.current.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", handler);
    return () => document.removeEventListener("mousedown", handler);
  }, [open]);

  const activeCount = columns.reduce((total, col) => {
    const nonAll = col.selected.filter((value) => value !== col.allLabel).length;
    return total + (nonAll === col.options.length ? 0 : nonAll);
  }, 0);

  const summary = activeCount === 0
    ? columns.map((col) => col.allLabel).join(" · ")
    : `${activeCount} filter${activeCount === 1 ? "" : "s"} active`;

  const toggle = (col: MultiSelectColumn, option: string) => {
    if (option === col.allLabel) {
      const isAllSelected = col.selected.length === col.options.length;
      col.onChange(isAllSelected ? [col.allLabel] : [col.allLabel, ...col.options]);
      return;
    }
    const withoutAll = col.selected.filter((value) => value !== col.allLabel);
    const next = withoutAll.includes(option)
      ? withoutAll.filter((value) => value !== option)
      : [...withoutAll, option];
    col.onChange(next.length === col.options.length ? [col.allLabel, ...col.options] : next.length ? next : [col.allLabel]);
  };

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        aria-expanded={open}
        className={`inline-flex h-9 items-center gap-2 rounded-lg border px-3 text-xs font-semibold outline-none transition-colors focus-visible:ring-2 focus-visible:ring-emerald-500/50 ${activeCount ? "border-slate-900 bg-slate-900 text-white" : "border-slate-200 bg-surface text-slate-600 hover:bg-slate-50"}`}
      >
        {summary}
        <ChevronDown className={`size-3.5 shrink-0 transition-transform ${open ? "rotate-180" : ""}`} />
      </button>

      {open ? (
        <div className="absolute left-0 top-full z-30 mt-1.5 w-max min-w-[640px] rounded-xl border border-slate-200 bg-surface shadow-lg">
          <div className="grid grid-cols-3 gap-0">
            {columns.map((col) => {
              const allSelected = col.selected.length === col.options.length;
              return (
                <div key={col.label} className="border-r border-slate-100 p-3 last:border-r-0">
                  <p className="mb-2 text-[10px] font-bold uppercase tracking-wide text-slate-400">{col.label}</p>
                  <div className="space-y-0.5">
                    {[col.allLabel, ...col.options].map((option) => {
                      const checked = option === col.allLabel ? allSelected : col.selected.includes(option);
                      return (
                        <button
                          key={option}
                          type="button"
                          onClick={() => toggle(col, option)}
                          className={`flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-xs font-medium transition-colors ${checked ? "bg-slate-900/5 text-slate-900" : "text-slate-500 hover:bg-slate-50 hover:text-slate-800"}`}
                        >
                          <span className={`flex size-3.5 shrink-0 items-center justify-center rounded border transition-colors ${checked ? "border-slate-900 bg-slate-900" : "border-slate-300 bg-white"}`}>
                            {checked ? <svg viewBox="0 0 12 12" className="size-2.5 text-white" fill="none" stroke="currentColor" strokeWidth={2.5} strokeLinecap="round" strokeLinejoin="round"><path d="M2.5 6.5l2.5 2.5 4.5-5" /></svg> : null}
                          </span>
                          <span className="min-w-0 truncate">{option}</span>
                        </button>
                      );
                    })}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      ) : null}
    </div>
  );
}

export function Metric({ label, value, detail, tone = "slate" }: { label: string; value: string; detail?: string; tone?: Tone }) {
  return (
    <div className="min-w-0 rounded-xl border border-slate-100 bg-surface p-4">
      <div className="truncate text-[11px] font-medium text-slate-400">{label}</div>
      <div className={`mt-1 truncate font-display text-lg font-bold ${textTones[tone]}`}>{value}</div>
      {detail ? <div className="mt-0.5 truncate text-[11px] font-medium text-slate-500">{detail}</div> : null}
    </div>
  );
}

export function Panel({ title, action, children, className = "" }: { title: string; action?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`min-w-0 rounded-xl border border-slate-100 bg-surface ${className}`}>
      <header className="flex min-w-0 flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-4 py-3">
        <h2 className="truncate font-display text-sm font-bold text-slate-900">{title}</h2>
        {action}
      </header>
      <div className="p-4">{children}</div>
    </section>
  );
}

export function Signal({ label, tone }: { label: string; tone: Tone }) {
  return <StatusBadge label={label} tone={tone} />;
}

export function RatioBar({ value, tone = "emerald", label }: { value: number; tone?: Tone; label: string }) {
  return (
    <div className="flex min-w-0 items-center gap-2">
      <div aria-label={label} className="h-1.5 w-16 overflow-hidden rounded-full bg-slate-100 sm:w-20">
        <div className={`h-full rounded-full ${barTones[tone]}`} style={{ width: `${Math.max(2, Math.min(100, value))}%` }} />
      </div>
      <span className="shrink-0 text-[11px] font-semibold tabular-nums text-slate-600">{Math.round(value)}%</span>
    </div>
  );
}
