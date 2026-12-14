"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Check, ChevronDown, RefreshCw, Search } from "lucide-react";
import { PageHeader } from "../shared/ui";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

type TraceSpan = {
  id: string;
  span_kind: string;
  name: string;
  status: "running" | "success" | "error";
  model: string | null;
  provider: string | null;
  latency_ms: number | null;
  prompt_tokens: number | null;
  completion_tokens: number | null;
  total_tokens: number | null;
  cost_usd: number | null;
  input_artifact_ids: string[];
  output_artifact_ids: string[];
  input: Record<string, unknown> | null;
  output: Record<string, unknown> | null;
  started_at: string;
  completed_at: string | null;
};

type TraceMessage = {
  id: string;
  role: "user" | "assistant" | "system" | "tool";
  content: string | null;
  artifact_ids: string[];
} | null;

type Trace = {
  id: string;
  conversation_id: string | null;
  channel: "chat" | "voice";
  conversation_title: string | null;
  status: "running" | "success" | "error";
  started_at: string;
  completed_at: string | null;
  latency_ms: number | null;
  input: TraceMessage;
  output: TraceMessage;
  input_artifact_ids: string[];
  output_artifact_ids: string[];
  spans: TraceSpan[];
};

type TraceFilter = "all" | "error" | "running" | "success";
type ChannelFilter = "all" | Trace["channel"];

const statusStyles: Record<Trace["status"], string> = {
  running: "bg-blue-50 text-blue-700 dark:bg-blue-500/15 dark:text-blue-300",
  success: "bg-emerald-50 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300",
  error: "bg-rose-50 text-rose-700 dark:bg-rose-500/15 dark:text-rose-300",
};

const focusRing =
  "outline-none focus-visible:ring-2 focus-visible:ring-emerald-500/50 focus-visible:ring-offset-2 dark:focus-visible:ring-offset-zinc-900";

function formatDateTime(value: string): string {
  const date = new Date(value);
  const timePart = (part: number) => String(part).padStart(2, "0");
  return `${timePart(date.getMonth() + 1)}.${timePart(date.getDate())} ${timePart(date.getHours())}:${timePart(date.getMinutes())}`;
}

function shortId(value: string): string {
  return value.slice(0, 8);
}

function relativeTime(value: string): string {
  const minutes = Math.max(0, Math.round((Date.now() - new Date(value).getTime()) / 60000));
  if (minutes < 1) return "Now";
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  return `${Math.floor(hours / 24)}d ago`;
}

function formatSpanIO(value: Record<string, unknown> | null): string | null {
  if (!value) return null;
  const entries = Object.entries(value)
    .filter(([, v]) => v !== null && v !== undefined && v !== "")
    .map(([key, v]) => {
      const text = typeof v === "string" ? v : JSON.stringify(v, null, 2);
      return `${key}: ${text}`;
    });
  return entries.length > 0 ? entries.join("\n") : null;
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="min-w-0 rounded-xl border border-slate-100 bg-white px-3 py-2.5 dark:border-white/10 dark:bg-zinc-900">
      <p className="truncate text-xs font-semibold text-slate-500 dark:text-zinc-400">{label}</p>
      <p className="mt-0.5 truncate font-display text-sm font-bold tabular-nums text-slate-900 dark:text-white">{value}</p>
    </div>
  );
}

function FilterGroup({
  options,
  value,
  onChange,
}: {
  options: Array<{ label: string; value: string }>;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <div className="flex h-10 items-center rounded-xl bg-slate-100 p-1 dark:bg-white/10">
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          onClick={() => onChange(option.value)}
          className={`h-8 rounded-lg px-2.5 text-xs font-semibold transition-colors ${focusRing} ${
            option.value === value
              ? "bg-white text-slate-900 shadow-xs dark:bg-zinc-900 dark:text-white"
              : "text-slate-500 hover:text-slate-700 dark:text-zinc-400 dark:hover:text-zinc-200"
          }`}
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}

export default function TracesPage({ hideHeader = false }: { hideHeader?: boolean } = {}) {
  const [traces, setTraces] = useState<Trace[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedTraceId, setSelectedTraceId] = useState<string | null>(null);
  const [expandedSpanIds, setExpandedSpanIds] = useState<Set<string>>(new Set());
  const [traceFilter, setTraceFilter] = useState<TraceFilter>("all");
  const [channelFilter, setChannelFilter] = useState<ChannelFilter>("all");
  const [query, setQuery] = useState("");

  const refresh = useCallback(async () => {
    setRefreshing(true);
    setError(null);
    try {
      const response = await fetch(`${API_URL}/traces?limit=100`);
      if (!response.ok) throw new Error(`API responded ${response.status}`);
      setTraces(await response.json());
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to load traces.");
    } finally {
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    const load = async () => {
      try {
        await refresh();
      } finally {
        setLoading(false);
      }
    };

    void load();
  }, [refresh]);

  const sortedTraces = useMemo(() => {
    return [...traces].sort((left, right) => {
      return new Date(right.started_at).getTime() - new Date(left.started_at).getTime();
    });
  }, [traces]);

  const normalizedQuery = query.trim().toLowerCase();
  const filteredTraces = useMemo(() => {
    return sortedTraces.filter((trace) => {
      const matchesStatus = traceFilter === "all" || trace.status === traceFilter;
      const matchesChannel = channelFilter === "all" || trace.channel === channelFilter;
      const content = [trace.input?.content, trace.conversation_title, trace.output?.content, trace.id]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();
      return matchesStatus && matchesChannel && (!normalizedQuery || content.includes(normalizedQuery));
    });
  }, [channelFilter, normalizedQuery, sortedTraces, traceFilter]);

  const selectedTrace =
    filteredTraces.find((trace) => trace.id === selectedTraceId) ?? filteredTraces[0] ?? null;
  const errors = traces.filter((trace) => trace.status === "error").length;
  const running = traces.filter((trace) => trace.status === "running").length;
  const measured = traces.filter((trace) => trace.latency_ms !== null);
  const averageLatency = measured.length
    ? Math.round(measured.reduce((total, trace) => total + (trace.latency_ms ?? 0), 0) / measured.length)
    : 0;
  const totalCost = traces.reduce(
    (total, trace) => total + trace.spans.reduce((spanTotal, span) => spanTotal + (span.cost_usd ?? 0), 0),
    0,
  );

  const selectTrace = (traceId: string) => {
    setSelectedTraceId(traceId);
    setExpandedSpanIds(new Set());
  };

  const toggleSpan = (spanId: string) => {
    setExpandedSpanIds((current) => {
      const next = new Set(current);
      if (next.has(spanId)) next.delete(spanId);
      else next.add(spanId);
      return next;
    });
  };

  return (
    <div className="space-y-3">
      {!hideHeader ? <PageHeader title="Traces" /> : null}

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Metric label="Errors" value={String(errors)} />
        <Metric label="Running" value={String(running)} />
        <Metric label="Avg latency" value={averageLatency ? `${averageLatency} ms` : "—"} />
        <Metric label="AI cost" value={totalCost ? `$${totalCost.toFixed(2)}` : "—"} />
      </div>

      <div className="flex flex-col gap-3 xl:flex-row xl:items-center xl:justify-between">
        <div className="flex flex-wrap items-center gap-2">
          <FilterGroup
            options={[
              { label: "All", value: "all" },
              { label: "Errors", value: "error" },
              { label: "Running", value: "running" },
              { label: "Success", value: "success" },
            ]}
            value={traceFilter}
            onChange={(value) => setTraceFilter(value as TraceFilter)}
          />
          <FilterGroup
            options={[
              { label: "All", value: "all" },
              { label: "Chat", value: "chat" },
              { label: "Voice", value: "voice" },
            ]}
            value={channelFilter}
            onChange={(value) => setChannelFilter(value as ChannelFilter)}
          />
        </div>

        <div className="flex items-center gap-2">
          <div className="relative min-w-0 flex-1 sm:w-64">
            <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-slate-400 dark:text-zinc-500" />
            <input
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Search traces"
              aria-label="Search traces"
              className={`h-10 w-full rounded-xl border border-slate-200 bg-white pl-9 pr-3 text-sm text-slate-800 outline-none transition-colors placeholder:text-slate-400 focus:border-emerald-500 dark:border-white/10 dark:bg-zinc-900 dark:text-zinc-100 dark:placeholder:text-zinc-500 ${focusRing}`}
            />
          </div>
          <button
            type="button"
            onClick={() => void refresh()}
            disabled={refreshing}
            className={`inline-flex h-10 items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 text-xs font-semibold text-slate-700 transition-colors hover:bg-slate-50 disabled:opacity-50 dark:border-white/10 dark:bg-zinc-900 dark:text-zinc-300 dark:hover:bg-white/10 ${focusRing}`}
          >
            <RefreshCw className={`size-3.5 ${refreshing ? "motion-safe:animate-spin" : ""}`} />
            Refresh
          </button>
        </div>
      </div>

      {error ? (
        <div className="rounded-xl border border-rose-100 bg-rose-50 px-4 py-3 text-sm text-rose-700 dark:border-rose-500/20 dark:bg-rose-500/10 dark:text-rose-300">{error}</div>
      ) : null}

      {loading ? (
        <div className="grid gap-3 lg:grid-cols-[300px_minmax(0,1fr)]">
          <div className="h-80 animate-pulse rounded-2xl bg-slate-100 dark:bg-white/5" />
          <div className="h-80 animate-pulse rounded-2xl bg-slate-100 dark:bg-white/5" />
        </div>
      ) : filteredTraces.length === 0 ? (
        <div className="rounded-2xl border border-slate-100 bg-white p-8 text-center text-sm text-slate-500 dark:border-white/10 dark:bg-zinc-900 dark:text-zinc-400">
          No traces match these filters.
        </div>
      ) : (
        <div className="grid min-h-0 gap-4 lg:grid-cols-[300px_minmax(0,1fr)]">
          <aside className="max-h-[70vh] min-h-0 overflow-y-auto rounded-2xl border border-slate-100 bg-white dark:border-white/10 dark:bg-zinc-900">
            {filteredTraces.map((trace) => {
              const selected = selectedTrace?.id === trace.id;
              return (
                <button
                  key={trace.id}
                  type="button"
                  onClick={() => selectTrace(trace.id)}
                  className={`w-full border-b border-slate-50 px-4 py-3 text-left transition-colors last:border-0 hover:bg-slate-50 dark:border-white/5 dark:hover:bg-white/5 ${focusRing} ${
                    selected ? "bg-slate-50 dark:bg-white/5" : "bg-white dark:bg-zinc-900"
                  }`}
                >
                  <div className="flex min-w-0 items-center gap-2">
                    <span className={`inline-flex rounded px-1.5 py-0.5 text-app font-semibold capitalize ${statusStyles[trace.status]}`}>
                      {trace.status}
                    </span>
                    <span className="ml-auto shrink-0 text-app font-semibold text-slate-400 dark:text-zinc-500">
                      {relativeTime(trace.started_at)}
                    </span>
                  </div>
                  <p className="mt-1 truncate text-sm font-medium text-slate-900 dark:text-zinc-100">
                    {trace.input?.content || trace.conversation_title || "Untitled trace"}
                  </p>
                  <p className="mt-0.5 truncate text-xs text-slate-500 dark:text-zinc-400">
                    {trace.channel} · {trace.latency_ms ?? 0} ms · {trace.spans.length} spans
                  </p>
                </button>
              );
            })}
          </aside>

          <section className="max-h-[70vh] min-w-0 overflow-y-auto rounded-2xl border border-slate-100 bg-white dark:border-white/10 dark:bg-zinc-900">
            {selectedTrace ? (
              <div className="min-w-0">
                <div className="border-b border-slate-100 p-4 dark:border-white/10">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className={`inline-flex rounded px-2 py-0.5 text-app font-semibold capitalize ${statusStyles[selectedTrace.status]}`}>
                      {selectedTrace.status === "success" ? <Check className="mr-1 size-3" /> : null}
                      {selectedTrace.status}
                    </span>
                    <span className="rounded bg-slate-100 px-1.5 py-0.5 text-app font-semibold capitalize text-slate-600 dark:bg-white/10 dark:text-zinc-300">
                      {selectedTrace.channel}
                    </span>
                    <span className="font-mono text-xs text-slate-500 dark:text-zinc-400">{shortId(selectedTrace.id)}</span>
                    <span className="ml-auto text-xs font-semibold text-slate-500 dark:text-zinc-400">
                      {formatDateTime(selectedTrace.started_at)}
                    </span>
                  </div>
                  <p className="mt-2 break-words text-sm text-slate-800 dark:text-zinc-100">
                    {selectedTrace.input?.content || selectedTrace.conversation_title || "Untitled trace"}
                  </p>
                </div>

                <div className="grid grid-cols-2 gap-3 p-4 sm:grid-cols-4">
                  <Metric label="Latency" value={`${selectedTrace.latency_ms ?? 0} ms`} />
                  <Metric label="Tokens" value={String(selectedTrace.spans.reduce((total, span) => total + (span.total_tokens ?? 0), 0))} />
                  <Metric label="Spans" value={String(selectedTrace.spans.length)} />
                  <Metric
                    label="Cost"
                    value={
                      selectedTrace.spans.some((span) => span.cost_usd !== null)
                        ? `$${selectedTrace.spans
                            .reduce((total, span) => total + (span.cost_usd ?? 0), 0)
                            .toFixed(4)}`
                        : "—"
                    }
                  />
                </div>

                <div className="space-y-3 px-4 pb-4">
                  {[
                    { label: "Input", message: selectedTrace.input },
                    { label: "Output", message: selectedTrace.output },
                  ].map((entry) => (
                    <article key={entry.label} className="min-w-0 rounded-xl border border-slate-100 p-3 dark:border-white/10">
                      <p className="text-xs font-semibold text-slate-500 dark:text-zinc-400">{entry.label}</p>
                      <p className="mt-1 break-words text-sm text-slate-800 dark:text-zinc-100">{entry.message?.content || "—"}</p>
                    </article>
                  ))}

                  <div className="space-y-2">
                    {selectedTrace.spans.map((span) => {
                      const expanded = expandedSpanIds.has(span.id);
                      return (
                        <div key={span.id} className="overflow-hidden rounded-xl">
                          <button
                            type="button"
                            onClick={() => toggleSpan(span.id)}
                            aria-expanded={expanded}
                            className={`flex w-full min-w-0 items-center gap-2 px-3 py-2.5 text-left transition-colors hover:bg-slate-50 dark:hover:bg-white/5 ${focusRing} ${expanded ? "bg-slate-50 dark:bg-white/5" : ""}`}
                          >
                            <span className={`inline-flex rounded px-1.5 py-0.5 text-app font-semibold capitalize ${statusStyles[span.status]}`}>
                              {span.status}
                            </span>
                            <span className="min-w-0 flex-1 truncate text-sm font-medium text-slate-900 dark:text-zinc-100">
                              {span.name || span.span_kind}
                            </span>
                            <span className="shrink-0 text-xs font-semibold tabular-nums text-slate-500 dark:text-zinc-400">
                              {span.latency_ms ?? 0} ms
                            </span>
                            <ChevronDown className={`size-3.5 shrink-0 text-slate-400 transition-transform duration-200 dark:text-zinc-500 ${expanded ? "rotate-180" : ""}`} />
                          </button>

                          {expanded ? (
                            <div className="p-3 text-sm text-slate-700 dark:text-zinc-300">
                              <dl className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                                {[
                                  ["Model", span.model ?? "—"],
                                  ["Provider", span.provider ?? "—"],
                                  ["Tokens", String(span.total_tokens ?? 0)],
                                  ["Cost", span.cost_usd === null ? "—" : `$${span.cost_usd.toFixed(4)}`],
                                ].map(([label, value]) => (
                                  <div key={label} className="min-w-0">
                                    <dt className="truncate text-xs font-semibold text-slate-500 dark:text-zinc-400">{label}</dt>
                                    <dd className="truncate text-sm text-slate-800 dark:text-zinc-100">{value}</dd>
                                  </div>
                                ))}
                              </dl>
                              {(() => {
                                const spanInput = formatSpanIO(span.input);
                                const spanOutput = formatSpanIO(span.output);
                                if (!spanInput && !spanOutput) return null;
                                return (
                                  <div className="mt-3 space-y-2">
                                    {spanInput ? (
                                      <div className="min-w-0 rounded-lg bg-slate-50 p-2.5 dark:bg-white/5">
                                        <p className="text-xs font-semibold text-slate-500 dark:text-zinc-400">Input</p>
                                        <pre className="mt-1 max-h-48 overflow-auto whitespace-pre-wrap break-words text-xs text-slate-800 dark:text-zinc-100">{spanInput}</pre>
                                      </div>
                                    ) : null}
                                    {spanOutput ? (
                                      <div className="min-w-0 rounded-lg bg-slate-50 p-2.5 dark:bg-white/5">
                                        <p className="text-xs font-semibold text-slate-500 dark:text-zinc-400">Output</p>
                                        <pre className="mt-1 max-h-48 overflow-auto whitespace-pre-wrap break-words text-xs text-slate-800 dark:text-zinc-100">{spanOutput}</pre>
                                      </div>
                                    ) : null}
                                  </div>
                                );
                              })()}
                            </div>
                          ) : null}
                        </div>
                      );
                    })}
                  </div>
                </div>
              </div>
            ) : null}
          </section>
        </div>
      )}
    </div>
  );
}
