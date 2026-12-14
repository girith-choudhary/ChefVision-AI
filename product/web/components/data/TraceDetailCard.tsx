"use client";

import { useState } from "react";
import { Check, ChevronDown } from "lucide-react";

export type TraceSpan = {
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
  error?: Record<string, unknown> | null;
  started_at: string;
  completed_at: string | null;
};

export type TraceMessage = {
  id: string;
  role: "user" | "assistant" | "system" | "tool";
  content: string | null;
  artifact_ids: string[];
} | null;

export type Trace = {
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
  metadata?: Record<string, unknown> | null;
  spans: TraceSpan[];
};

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

function formatSpanIO(value: Record<string, unknown> | null): string | null {
  if (!value) return null;
  const entries = Object.entries(value)
    .filter(([, item]) => item !== null && item !== undefined && item !== "")
    .map(([key, item]) => {
      const text = typeof item === "string" ? item : JSON.stringify(item, null, 2);
      return `${key}: ${text}`;
    });
  return entries.length > 0 ? entries.join("\n") : null;
}

function rawJson(value: unknown): string {
  return JSON.stringify(value, null, 2);
}

export default function TraceDetailCard({ trace }: { trace: Trace }) {
  const [expandedSpanIds, setExpandedSpanIds] = useState<Set<string>>(new Set());

  const toggleSpan = (spanId: string) => {
    setExpandedSpanIds((current) => {
      const next = new Set(current);
      if (next.has(spanId)) next.delete(spanId);
      else next.add(spanId);
      return next;
    });
  };

  return (
    <div className="min-w-0">
      <div className="border-b border-slate-100 p-4 dark:border-white/10">
        <div className="flex flex-wrap items-center gap-2">
          <span className={`inline-flex rounded px-2 py-0.5 text-app font-semibold capitalize ${statusStyles[trace.status]}`}>
            {trace.status === "success" ? <Check className="mr-1 size-3" /> : null}
            {trace.status}
          </span>
          <span className="rounded bg-slate-100 px-1.5 py-0.5 text-app font-semibold capitalize text-slate-600 dark:bg-white/10 dark:text-zinc-300">
            {trace.channel}
          </span>
          <span className="font-mono text-xs text-slate-500 dark:text-zinc-400">{shortId(trace.id)}</span>
          <span className="ml-auto text-xs font-semibold text-slate-500 dark:text-zinc-400">
            {formatDateTime(trace.started_at)}
          </span>
        </div>
        <p className="mt-2 break-words text-sm text-slate-800 dark:text-zinc-100">
          {trace.input?.content || trace.conversation_title || "Untitled trace"}
        </p>
        {trace.metadata?.error ? (
          <div className="mt-3 rounded-lg bg-rose-50 p-2.5 dark:bg-rose-500/10">
            <p className="text-xs font-semibold text-rose-700 dark:text-rose-300">Trace error</p>
            <pre className="mt-1 max-h-64 overflow-auto whitespace-pre-wrap break-words font-mono text-xs text-rose-800 dark:text-rose-200">
              {rawJson(trace.metadata.error)}
            </pre>
          </div>
        ) : null}
      </div>

      <div className="grid grid-cols-4 gap-4 border-b border-slate-100 px-4 py-3 dark:border-white/10">
        <div className="min-w-0">
          <p className="truncate text-xs font-semibold text-slate-500 dark:text-zinc-400">Latency</p>
          <p className="mt-0.5 truncate font-display text-sm font-bold tabular-nums text-slate-900 dark:text-white">{trace.latency_ms ?? 0} ms</p>
        </div>
        <div className="min-w-0">
          <p className="truncate text-xs font-semibold text-slate-500 dark:text-zinc-400">Tokens</p>
          <p className="mt-0.5 truncate font-display text-sm font-bold tabular-nums text-slate-900 dark:text-white">
            {trace.spans.reduce((total, span) => total + (span.total_tokens ?? 0), 0)}
          </p>
        </div>
        <div className="min-w-0">
          <p className="truncate text-xs font-semibold text-slate-500 dark:text-zinc-400">Spans</p>
          <p className="mt-0.5 truncate font-display text-sm font-bold tabular-nums text-slate-900 dark:text-white">{trace.spans.length}</p>
        </div>
        <div className="min-w-0">
          <p className="truncate text-xs font-semibold text-slate-500 dark:text-zinc-400">Cost</p>
          <p className="mt-0.5 truncate font-display text-sm font-bold tabular-nums text-slate-900 dark:text-white">
            {trace.spans.some((span) => span.cost_usd !== null)
              ? `$${trace.spans.reduce((total, span) => total + (span.cost_usd ?? 0), 0).toFixed(4)}`
              : "—"}
          </p>
        </div>
      </div>

      <div className="space-y-3 px-4 pb-4">
        <div className="space-y-2">
          {trace.spans.map((span) => {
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

                {span.error ? (
                  <div className="border-t border-rose-100 bg-rose-50 p-3 dark:border-rose-500/20 dark:bg-rose-500/10">
                    <p className="text-xs font-semibold uppercase tracking-wide text-rose-700 dark:text-rose-300">Raw error</p>
                    <pre className="mt-1 max-h-64 overflow-auto whitespace-pre-wrap break-words font-mono text-xs text-rose-800 dark:text-rose-200">
                      {rawJson(span.error)}
                    </pre>
                  </div>
                ) : null}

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
                      const rawError = span.error ? rawJson(span.error) : null;
                      if (!spanInput && !spanOutput && !rawError) return null;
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
                          {rawError ? (
                            <div className="min-w-0 rounded-lg bg-rose-50 p-2.5 dark:bg-rose-500/10">
                              <p className="text-xs font-semibold text-rose-700 dark:text-rose-300">Error</p>
                              <pre className="mt-1 max-h-48 overflow-auto whitespace-pre-wrap break-words font-mono text-xs text-rose-800 dark:text-rose-200">{rawError}</pre>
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

        <article className="min-w-0 rounded-xl border border-slate-100 p-3 dark:border-white/10">
          <p className="text-xs font-semibold text-slate-500 dark:text-zinc-400">Output</p>
          <p className="mt-1 break-words text-sm text-slate-800 dark:text-zinc-100">{trace.output?.content || "—"}</p>
        </article>
      </div>
    </div>
  );
}
