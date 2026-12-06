"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ChevronLeft, ChevronRight, Clock } from "lucide-react";
import { PageHeader } from "../../shared/ui";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

type Shift = {
  id: number;
  start_time: string;
  end_time: string;
  ends_next_day: boolean;
  status: "available" | "unavailable";
  label: string | null;
};

type ScheduleDay = {
  date: string;
  open_time?: string;
  close_time?: string;
  available?: boolean;
  shifts: Shift[];
};

type Schedule = {
  restaurant: { id: number; name: string };
  start_date: string;
  days: ScheduleDay[];
};

type SetupStatus = {
  configured: boolean;
  restaurant: { id: number; name: string };
  default_open_time: string | null;
  default_close_time: string | null;
};

const inputClass =
  "h-10 rounded-xl border border-slate-200 bg-white px-3 text-sm text-slate-900 outline-none transition-colors focus:border-emerald-500";

function timeLabel(value?: string): string {
  if (!value) return "—";
  const [hour, minute] = value.split(":").map(Number);
  const period = hour >= 12 ? "PM" : "AM";
  return `${hour % 12 || 12}:${String(minute).padStart(2, "0")} ${period}`;
}

function dateLabel(value: string): { weekday: string; date: string } {
  const parsed = new Date(`${value}T00:00:00`);
  return {
    weekday: parsed.toLocaleDateString(undefined, { weekday: "long" }),
    date: parsed.toLocaleDateString(undefined, { month: "long", day: "numeric" }),
  };
}

function toDateKey(value: Date): string {
  return `${value.getFullYear()}-${String(value.getMonth() + 1).padStart(2, "0")}-${String(value.getDate()).padStart(2, "0")}`;
}

function getMonday(value: Date): Date {
  const date = new Date(value);
  date.setHours(0, 0, 0, 0);
  date.setDate(date.getDate() - ((date.getDay() + 6) % 7));
  return date;
}

function ShiftSkeleton() {
  return (
    <div className="relative h-11 overflow-hidden rounded-xl bg-slate-100">
      <div className="absolute inset-0 -translate-x-full bg-gradient-to-r from-transparent via-white to-transparent [animation:shimmer_1.4s_infinite]" />
    </div>
  );
}

export default function SchedulePage() {
  const [setup, setSetup] = useState<SetupStatus | null>(null);
  const [schedule, setSchedule] = useState<Schedule | null>(null);
  const [loading, setLoading] = useState(true);
  const [weekLoading, setWeekLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [openTime, setOpenTime] = useState("09:00");
  const [closeTime, setCloseTime] = useState("17:00");
  const [weekStart, setWeekStart] = useState(() => toDateKey(getMonday(new Date())));
  const dayColumnRefs = useRef<Map<string, HTMLElement>>(new Map());

  const loadSchedule = useCallback(async (startDate = weekStart) => {
    setWeekLoading(true);
    try {
      const response = await fetch(`${API_URL}/timesheet/schedule?start_date=${startDate}`);
      if (!response.ok) throw new Error(`Schedule request failed (${response.status})`);
      let data: Schedule = await response.json();

      if (!data.days.length) {
        await fetch(`${API_URL}/timesheet/weeks/${startDate}`, { method: "POST" });
        const refreshed = await fetch(`${API_URL}/timesheet/schedule?start_date=${startDate}`);
        if (!refreshed.ok) throw new Error(`Schedule request failed (${refreshed.status})`);
        data = await refreshed.json();
      }

      setSchedule(data);
    } finally {
      setWeekLoading(false);
    }
  }, [weekStart]);

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const response = await fetch(`${API_URL}/timesheet/setup`);
        if (!response.ok) throw new Error(`Setup request failed (${response.status})`);
        const data: SetupStatus = await response.json();
        setSetup(data);
      } catch (caught) {
        setError(caught instanceof Error ? caught.message : "Unable to load schedule.");
      } finally {
        setLoading(false);
      }
    };

    void load();
  }, []);

  useEffect(() => {
    if (setup?.configured) void loadSchedule();
  }, [loadSchedule, setup?.configured]);

  useEffect(() => {
    if (!schedule) return;

    for (const column of dayColumnRefs.current.values()) {
      const firstAvailable = column.querySelector<HTMLElement>("[data-first-available='true']");
      if (!firstAvailable) continue;
      const header = column.querySelector("header");
      column.scrollTop = firstAvailable.offsetTop - (header?.offsetHeight ?? 0);
    }
  }, [schedule]);

  async function saveSetup() {
    setSaving(true);
    setError(null);
    try {
      const response = await fetch(`${API_URL}/timesheet/setup`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ open_time: openTime, close_time: closeTime }),
      });
      if (!response.ok) {
        const body = await response.json().catch(() => null);
        throw new Error(body?.detail ?? `Setup failed (${response.status})`);
      }
      await loadSchedule(weekStart);
      setSetup((current) => current ? { ...current, configured: true } : current);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to save schedule.");
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return (
      <div className="space-y-5">
        <PageHeader title="Schedule" />
        <p className="text-sm text-slate-500">Loading schedule…</p>
      </div>
    );
  }

  if (setup && !setup.configured) {
    return (
      <div className="space-y-8">
        <PageHeader title="Schedule" />
        <div className="mx-auto max-w-lg rounded-2xl border border-slate-100 bg-white p-6">
          <div className="flex size-11 items-center justify-center rounded-xl bg-slate-50 text-slate-500">
            <Clock className="size-5" />
          </div>
          <h2 className="mt-4 font-display text-xl font-bold tracking-tight text-slate-900">
            Set your operating hours
          </h2>
          <form
            className="mt-6 grid gap-4 sm:grid-cols-2"
            onSubmit={(event) => {
              event.preventDefault();
              void saveSetup();
            }}
          >
            <label className="space-y-1.5 text-xs font-semibold text-slate-500">
              Open time
              <input type="time" step={900} value={openTime} onChange={(event) => setOpenTime(event.target.value)} className={`${inputClass} w-full`} required />
            </label>
            <label className="space-y-1.5 text-xs font-semibold text-slate-500">
              Close time
              <input type="time" step={900} value={closeTime} onChange={(event) => setCloseTime(event.target.value)} className={`${inputClass} w-full`} required />
            </label>
            <button
              type="submit"
              disabled={saving}
              className="mt-2 inline-flex h-10 items-center justify-center rounded-xl bg-slate-900 px-4 text-sm font-semibold text-white transition-colors hover:bg-slate-800 disabled:opacity-50 sm:col-span-2"
            >
              {saving ? "Setting up…" : "Set up schedule"}
            </button>
          </form>
          {error ? <p className="mt-3 text-sm text-rose-600">{error}</p> : null}
        </div>
      </div>
    );
  }

  const changeWeek = (direction: "previous" | "next") => {
    setWeekStart((current) => {
      const date = new Date(`${current}T00:00:00`);
      date.setDate(date.getDate() + (direction === "previous" ? -7 : 7));
      return toDateKey(date);
    });
  };

  return (
    <div className="space-y-5">
      <PageHeader title="Schedule" />

      {error ? (
        <div className="rounded-xl border border-rose-100 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>
      ) : null}

      {schedule ? (
        <>
          <div className="mb-2 flex justify-end gap-2">
            <button
              type="button"
              onClick={() => changeWeek("previous")}
              disabled={weekLoading}
              aria-label="Previous week"
              className="flex size-8 items-center justify-center rounded-full border border-slate-200 bg-white text-slate-500 transition-colors hover:bg-slate-50 hover:text-slate-900"
            >
              <ChevronLeft className="size-4" />
            </button>
            <button
              type="button"
              onClick={() => changeWeek("next")}
              disabled={weekLoading}
              aria-label="Next week"
              className="flex size-8 items-center justify-center rounded-full border border-slate-200 bg-white text-slate-500 transition-colors hover:bg-slate-50 hover:text-slate-900"
            >
              <ChevronRight className="size-4" />
            </button>
          </div>

          <div className="overflow-x-auto pb-2">
            <div className="grid min-w-[1120px] touch-pan-x grid-cols-7">
              {Array.from({ length: 7 }, (_, index) => {
                const date = new Date(`${weekStart}T00:00:00`);
                date.setDate(date.getDate() + index);
                const dateString = toDateKey(date);
                const day = schedule.days.find((item) => item.date === dateString) ?? { date: dateString, shifts: [] };
                const labels = dateLabel(day.date);
                const firstAvailableIndex = day.shifts.findIndex((shift) => shift.status === "available");
                return (
                  <section
                    key={day.date}
                    ref={(element) => {
                      if (element) dayColumnRefs.current.set(day.date, element);
                      else dayColumnRefs.current.delete(day.date);
                    }}
                    className="relative flex max-h-[560px] flex-col overflow-y-auto"
                  >
                    <header className="sticky top-0 z-10 border-b border-slate-100 bg-white/95 p-3 backdrop-blur">
                      <div className="space-y-1">
                        <p className="text-sm font-semibold text-slate-900">{labels.weekday}</p>
                        <p className="text-xs text-slate-400">{labels.date}</p>
                      </div>
                    </header>

                    <div className="space-y-1.5 p-2">
                      {weekLoading
                        ? Array.from({ length: 10 }, (_, shiftIndex) => <ShiftSkeleton key={shiftIndex} />)
                        : day.shifts.map((shift, shiftIndex) => (
                            <div
                              key={shift.id}
                              data-first-available={shiftIndex === firstAvailableIndex ? "true" : undefined}
                              className={`rounded-xl px-2.5 py-2 transition-colors ${
                                shift.status === "available"
                                  ? "bg-emerald-50 text-emerald-700"
                                  : "bg-white text-slate-400"
                              }`}
                            >
                              <p className="text-xs font-semibold">{timeLabel(shift.start_time)}</p>
                              <p className="mt-0.5 text-[10px]">{timeLabel(shift.end_time)}</p>
                            </div>
                          ))}
                      {!weekLoading && day.shifts.length === 0 ? (
                        <p className="p-3 text-xs text-slate-400">Closed</p>
                      ) : null}
                    </div>
                  </section>
                );
              })}
            </div>
          </div>
        </>
      ) : (
        <p className="text-sm text-slate-500">No schedule found.</p>
      )}
    </div>
  );
}
