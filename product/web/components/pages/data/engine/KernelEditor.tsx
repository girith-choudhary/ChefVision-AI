"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { FileCode, RefreshCw, Save } from "lucide-react";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

type KernelStage = {
  order: number;
  id: string;
  title: string;
  detail: string;
  filename: string;
  code: string;
};

export default function KernelEditor() {
  const [stages, setStages] = useState<KernelStage[]>([]);
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [selectedFilename, setSelectedFilename] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pickerOpen, setPickerOpen] = useState(false);
  const pickerRef = useRef<HTMLDivElement | null>(null);

  const loadStages = useCallback(async () => {
    setError(null);
    const response = await fetch(`${API_URL}/llm/kernel/stages`);
    if (!response.ok) {
      throw new Error(`API responded ${response.status}`);
    }
    const loaded: KernelStage[] = await response.json();
    setStages(loaded);
    setDrafts(Object.fromEntries(loaded.map((stage) => [stage.filename, stage.code])));
    setSelectedFilename((current) => current ?? loaded[0]?.filename ?? null);
  }, []);

  useEffect(() => {
    const closePicker = (event: MouseEvent) => {
      if (!pickerRef.current?.contains(event.target as Node)) {
        setPickerOpen(false);
      }
    };

    document.addEventListener("pointerdown", closePicker);
    let active = true;
    const load = async () => {
      try {
        await loadStages();
      } catch (caught) {
        if (active) {
          setError(caught instanceof Error ? caught.message : "Unable to load kernel stages.");
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    };

    void load();
    return () => {
      active = false;
      document.removeEventListener("pointerdown", closePicker);
    };
  }, [loadStages]);

  const selected = stages.find((stage) => stage.filename === selectedFilename) ?? stages[0] ?? null;
  const draft = selected ? drafts[selected.filename] ?? selected.code : "";
  const dirty = selected ? draft !== selected.code : false;

  const saveStage = async () => {
    if (!selected || !dirty || saving) return;
    setSaving(true);
    setError(null);
    try {
      const response = await fetch(
        `${API_URL}/llm/kernel/files/${encodeURIComponent(selected.filename)}`,
        {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ code: draft }),
        },
      );
      if (!response.ok) {
        throw new Error(`Save failed with status ${response.status}`);
      }
      const saved: KernelStage = await response.json();
      setStages((current) => current.map((stage) => stage.filename === saved.filename ? saved : stage));
      setDrafts((current) => ({ ...current, [saved.filename]: saved.code }));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to save kernel stage.");
    } finally {
      setSaving(false);
    }
  };

  const lineCount = draft.split("\n").length;

  return (
    <section className="overflow-hidden border border-slate-100 bg-white">
      <div className="flex items-center justify-between gap-3 border-b border-slate-100 px-4 py-3">
        <div className="flex min-w-0 items-center gap-2">
          <FileCode className="size-4 shrink-0 text-slate-500" />
          <div className="relative min-w-0" ref={pickerRef}>
            <button
              type="button"
              aria-haspopup="listbox"
              aria-expanded={pickerOpen}
              onClick={() => setPickerOpen((open) => !open)}
              className="flex w-full min-w-56 cursor-pointer items-center gap-3 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-left transition-colors hover:bg-slate-50"
            >
              <span className="flex size-6 shrink-0 items-center justify-center rounded-md bg-slate-900 text-[10px] font-bold tabular-nums text-white">
                {String(selected?.order ?? 1).padStart(2, "0")}
              </span>
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-semibold text-slate-900">
                  {selected?.title ?? "Select stage"}
                </span>
                <span className="block truncate text-[10px] text-slate-500">{selected?.detail}</span>
              </span>
              <span className={`size-1.5 shrink-0 rounded-full ${dirty ? "bg-amber-500" : "bg-transparent"}`} />
            </button>

            {pickerOpen ? (
              <div
                role="listbox"
                className="absolute left-0 top-full z-30 mt-1 w-80 overflow-hidden rounded-xl border border-slate-100 bg-white shadow-xl"
              >
                {stages.map((stage) => {
                  const active = stage.filename === selected?.filename;
                  const stageDirty = (drafts[stage.filename] ?? stage.code) !== stage.code;
                  return (
                    <button
                      key={stage.filename}
                      type="button"
                      role="option"
                      aria-selected={active}
                      onClick={() => {
                        setSelectedFilename(stage.filename);
                        setPickerOpen(false);
                      }}
                      className={`flex w-full cursor-pointer items-center gap-3 px-2.5 py-2 text-left transition-colors ${
                        active ? "bg-slate-50" : "hover:bg-slate-50"
                      }`}
                    >
                      <span
                        className={`flex size-6 shrink-0 items-center justify-center rounded-md text-[10px] font-bold tabular-nums ${
                          active ? "bg-slate-900 text-white" : "bg-slate-100 text-slate-500"
                        }`}
                      >
                        {String(stage.order).padStart(2, "0")}
                      </span>
                      <span className="min-w-0 flex-1">
                        <span className="flex items-center gap-1.5">
                          <span className="truncate text-xs font-semibold text-slate-900">{stage.title}</span>
                          {stageDirty ? <span className="size-1.5 shrink-0 rounded-full bg-amber-500" /> : null}
                        </span>
                        <span className="block truncate text-[10px] text-slate-500">{stage.detail}</span>
                      </span>
                    </button>
                  );
                })}
              </div>
            ) : null}
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-2">
          <button
            type="button"
            onClick={() => void loadStages()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-semibold text-slate-700 transition-colors hover:bg-slate-50"
          >
            <RefreshCw className="size-3.5" />
            Refresh
          </button>
          <button
            type="button"
            disabled={!dirty || saving || loading}
            onClick={() => void saveStage()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-slate-800 disabled:opacity-50"
          >
            <Save className="size-3.5" />
            {saving ? "Saving" : "Save"}
          </button>
        </div>
      </div>

      {error ? (
        <div className="border-b border-rose-100 bg-rose-50 px-4 py-2 text-xs text-rose-700">{error}</div>
      ) : null}

      {loading ? (
        <div className="h-72 animate-pulse bg-slate-100" />
      ) : selected ? (
        <div className="flex min-h-[520px] font-mono text-xs leading-5">
            <div aria-hidden="true" className="w-12 select-none overflow-hidden border-r border-slate-100 bg-slate-50 py-3 text-right text-slate-400">
              {Array.from({ length: lineCount }, (_, index) => (
                <div key={index} className="pr-2">{index + 1}</div>
              ))}
            </div>
            <textarea
              aria-label={`Python editor for ${selected.filename}`}
              className="min-h-[520px] w-full resize-none bg-white px-3 py-3 text-slate-800 caret-emerald-600 outline-none"
              onChange={(event) => setDrafts((current) => ({
                ...current,
                [selected.filename]: event.target.value,
              }))}
              onKeyDown={(event) => {
                if (event.key !== "Tab") return;
                event.preventDefault();
                const target = event.currentTarget;
                const { selectionStart, selectionEnd, value } = target;
                const nextValue = `${value.slice(0, selectionStart)}  ${value.slice(selectionEnd)}`;
                setDrafts((current) => ({
                  ...current,
                  [selected.filename]: nextValue,
                }));
                requestAnimationFrame(() => {
                  target.selectionStart = selectionStart + 2;
                  target.selectionEnd = selectionStart + 2;
                });
              }}
              spellCheck={false}
              style={{ whiteSpace: "pre", overflowWrap: "normal" }}
              value={draft}
              wrap="off"
            />
          </div>
      ) : null}
    </section>
  );
}
