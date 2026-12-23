"use client";

import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import type { RefObject } from "react";
import { Activity, ArrowLeft, Bot, ListTodo, RefreshCw, Search, Sparkles } from "lucide-react";

import type { PromptAttachment } from "@/components/kokonutui/ai-prompt";
import type { ToolCallItem } from "@/components/kokonutui/ai-tool-calls";
import { useAuth } from "@/components/auth/auth-provider";
import RenderNode from "@/components/ask/RenderNode";
import MarkdownText from "@/components/ask/MarkdownText";
import { ChatLoading, ChatToolCalls, SourceStrip } from "@/components/home/chat-parts";
import type { ChatExchange } from "@/components/home/use-chat-session";
import type { ChatSession } from "@/components/home/use-chat-session";
import TraceDetailCard, { type Trace } from "@/components/data/TraceDetailCard";
import { apiGet, apiRequest } from "@/lib/api";

type PendingPrompt = {
  prompt: string;
  attachments: PromptAttachment[];
};

type MainAgentSurfaceProps = {
  activeSession?: ChatSession;
  scrollRef?: RefObject<HTMLElement | null>;
  thinking: boolean;
  pendingPrompt: PendingPrompt | null;
  pendingText: string;
  pendingCalls: ToolCallItem[];
  pendingSteps: {
    id: string;
    label: string;
    status: "running" | "done" | "error";
    detail?: string[];
  }[];
  pendingVisual: boolean;
  onAction: (value: string) => void;
};

type TraceTarget = {
  exchangeId: string;
  prompt: string;
  traceId: string | null;
};

const QUICK_STARTS = [
  { icon: Bot, label: "Create agent" },
  { icon: ListTodo, label: "Create task" },
  { icon: Search, label: "Get information" },
  { icon: Sparkles, label: "Anything you want" },
] as const;

function AttachmentPreview({ file }: { file: File }) {
  const [src, setSrc] = useState<string | null>(null);

  useEffect(() => {
    if (!file.type.startsWith("image/")) return;
    const url = URL.createObjectURL(file);
    setSrc(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  if (!src) return null;

  return (
    <img
      alt={file.name}
      className="max-h-44 w-auto max-w-full rounded-xl object-contain ring-1 ring-slate-200 dark:ring-white/10"
      src={src}
    />
  );
}

function AttachmentPreviews({ attachments }: { attachments: PromptAttachment[] }) {
  const images = attachments.filter(({ file }) => file.type.startsWith("image/"));

  if (images.length === 0) return null;

  return (
    <div className="flex flex-wrap justify-end gap-2">
      {images.map(({ file }, index) => (
        <AttachmentPreview file={file} key={`${file.name}-${index}`} />
      ))}
    </div>
  );
}

function RequestHeader({
  prompt,
  attachments,
  onTrace,
}: {
  prompt: string;
  attachments: PromptAttachment[];
  onTrace?: () => void;
}) {
  return (
    <div className="flex w-full items-start gap-3">
      {onTrace ? (
        <button
          aria-label={`View trace for request: ${prompt}`}
          className="-mt-1.5 flex size-9 shrink-0 items-center justify-center rounded-full bg-white text-slate-600 ring-1 ring-slate-200 transition-colors hover:bg-slate-100 hover:text-slate-900 dark:bg-zinc-900 dark:text-zinc-300 dark:ring-white/10 dark:hover:bg-white/10 dark:hover:text-white"
          onClick={onTrace}
          title="Open interaction trace"
          type="button"
        >
          <Activity aria-hidden className="size-4" />
        </button>
      ) : null}
      <div className="ml-auto flex max-w-[85%] justify-end">
        <div className="min-w-0">
          <AttachmentPreviews attachments={attachments} />
          <p className="text-app break-words font-normal text-black dark:text-white">{prompt}</p>
        </div>
      </div>
    </div>
  );
}

function InteractionTrace({
  target,
  onBack,
}: {
  target: TraceTarget;
  onBack: () => void;
}) {
  const [discoveredTraceId, setDiscoveredTraceId] = useState<string | null>(null);
  const [trace, setTrace] = useState<Trace | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      let activeTraceId = target.traceId ?? discoveredTraceId;
      if (!activeTraceId) {
        const traces = await apiGet<Trace[]>("/traces?limit=100");
        const candidates = traces.filter((candidate) => {
          const content = candidate.input?.content ?? "";
          return content === target.prompt || content.includes(target.prompt);
        });
        // Newest match first (the API sorts by started_at desc). During
        // streaming the live trace is the newest; stale "running" zombies
        // from crashed runs must never win over newer finished traces.
        const match = candidates[0] ?? null;
        activeTraceId = match?.id ?? null;
        setDiscoveredTraceId(activeTraceId);
      }

      if (!activeTraceId) {
        setTrace(null);
        setError("Trace is not available yet.");
        return;
      }

      const response = await apiRequest(`/data/traces/${activeTraceId}`);
      if (!response.ok) throw new Error(`API responded ${response.status}`);
      const payload = await response.json();
      const row = payload.trace;
      const findMessage = (messageId: unknown) => {
        const message = payload.messages.find((item: { id: unknown }) => item.id === messageId);
        return message ? {
          id: String(message.id),
          role: message.role,
          content: message.content,
          artifact_ids: (message.artifact_ids ?? []).map(String),
        } : null;
      };
      const normalized: Trace = {
        id: String(row.id),
        conversation_id: row.conversation_id ? String(row.conversation_id) : null,
        channel: "chat",
        conversation_title: null,
        status: row.status,
        started_at: row.started_at,
        completed_at: row.completed_at,
        latency_ms: row.latency_ms,
        input: findMessage(row.input_message_id),
        output: findMessage(row.output_message_id),
          metadata: row.metadata ?? row.metadata_ ?? null,
        input_artifact_ids: (row.input_artifact_ids ?? []).map(String),
        output_artifact_ids: (row.output_artifact_ids ?? []).map(String),
        spans: payload.spans.map((span: Record<string, unknown>) => ({
          ...span,
          id: String(span.id),
          cost_usd: span.cost_usd === null ? null : Number(span.cost_usd),
        })),
      };
      setTrace(normalized);
      setError(null);
    } catch (caught) {
      setTrace(null);
      setError(caught instanceof Error ? caught.message : "Unable to load trace.");
    } finally {
      setLoading(false);
    }
  }, [discoveredTraceId, target.prompt, target.traceId]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="text-scale-110 mx-auto w-full max-w-5xl">
      <div className="flex items-center justify-between gap-3">
        <button
          className="inline-flex h-9 items-center gap-2 rounded-full bg-white px-3 text-xs font-semibold text-slate-700 transition-colors hover:bg-slate-100 dark:bg-zinc-900 dark:text-zinc-300 dark:hover:bg-white/10 dark:hover:text-white"
          onClick={onBack}
          type="button"
        >
          <ArrowLeft aria-hidden className="size-4" />
          Back
        </button>
        <button
          aria-label="Refresh trace"
          className="inline-flex size-9 items-center justify-center rounded-full bg-white text-slate-600 transition-colors hover:bg-slate-100 hover:text-slate-900 disabled:opacity-50 dark:bg-zinc-900 dark:text-zinc-300 dark:hover:bg-white/10 dark:hover:text-white"
          disabled={loading}
          onClick={() => void load()}
          title="Refresh trace"
          type="button"
        >
          <RefreshCw aria-hidden className={`size-4 ${loading ? "motion-safe:animate-spin" : ""}`} />
        </button>
      </div>

      <div className="mt-3 overflow-hidden rounded-2xl border border-slate-100 bg-white dark:border-white/10 dark:bg-zinc-900">
        {loading ? (
          <div className="h-80 animate-pulse bg-slate-100" />
        ) : error ? (
          <div className="p-4 text-sm text-rose-700">{error}</div>
        ) : trace ? (
          <TraceDetailCard trace={trace} />
        ) : (
          <div className="p-4 text-sm text-slate-600 dark:text-zinc-300">Trace is not available yet.</div>
        )}
      </div>
    </div>
  );
}
export default function MainAgentSurface({
  activeSession,
  scrollRef,
  thinking,
  pendingPrompt,
  pendingText,
  pendingCalls,
  pendingSteps,
  pendingVisual,
  onAction,
}: MainAgentSurfaceProps) {
  const { user } = useAuth();
  const canViewTraces = Boolean(user?.is_admin);
  const [traceTarget, setTraceTarget] = useState<TraceTarget | null>(null);
  const isWorking = thinking && Boolean(pendingPrompt);
  const stickToBottomRef = useRef(true);

  useEffect(() => {
    const scroller = scrollRef?.current;
    if (!scroller) return;
    const handleScroll = () => {
      const distance = scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight;
      stickToBottomRef.current = distance < 64;
    };
    handleScroll();
    scroller.addEventListener("scroll", handleScroll, { passive: true });
    return () => scroller.removeEventListener("scroll", handleScroll);
  }, [scrollRef]);

  useLayoutEffect(() => {
    const scroller = scrollRef?.current;
    if (!scroller) return;
    // A new outgoing message should always bring the feed back to the bottom,
    // even if the user had scrolled up to read earlier exchanges.
    if (pendingPrompt) stickToBottomRef.current = true;
    if (!stickToBottomRef.current) return;
    scroller.scrollTop = scroller.scrollHeight;
  }, [
    activeSession?.id,
    activeSession?.exchanges.length,
    pendingPrompt,
    pendingText,
    pendingCalls.length,
    pendingSteps.length,
    pendingVisual,
    scrollRef,
  ]);

  if (!isWorking && !activeSession) {
    return (
      <div className="text-scale-110 flex min-h-full w-full items-center justify-center px-4 pb-8">
        <div className="grid w-full max-w-[25.2rem] grid-cols-2 gap-1">
          {QUICK_STARTS.map(({ icon: Icon, label }) => (
            <button
              className="flex items-center gap-2.5 bg-app-hover p-4 text-left transition-colors hover:bg-app-active focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-app-ring"
              key={label}
              onClick={() => onAction(label)}
              type="button"
            >
              <Icon aria-hidden className="size-4 shrink-0 text-app-muted" />
              <span className="font-display text-xs font-medium tracking-tight text-app-fg">
                {label}
              </span>
            </button>
          ))}
        </div>
      </div>
    );
  }

  if (traceTarget) {
    return (
      <InteractionTrace
        target={traceTarget}
        onBack={() => setTraceTarget(null)}
      />
    );
  }

  return (
    <div className="text-scale-110 mx-auto flex w-full max-w-5xl flex-col px-4 pt-6 sm:px-6 lg:px-8">
      <div className="flex flex-col gap-5">
        {activeSession?.exchanges.map((exchange) => (
          <div className="flex flex-col gap-5" key={`${activeSession?.id}-${exchange.id}`}>
            <RequestHeader
              attachments={exchange.attachments}
              onTrace={
                canViewTraces
                  ? () => setTraceTarget({
                      exchangeId: exchange.id,
                      prompt: exchange.prompt,
                      traceId: exchange.traceId ?? null,
                    })
                  : undefined
              }
              prompt={exchange.prompt}
            />
            {exchange.calls.length > 0 ? (
              <ChatToolCalls calls={exchange.calls} thinking={false} />
            ) : null}
            <div className="max-w-full">
              <RenderNode
                node={exchange.ui}
                onAction={(_, label) => onAction(label)}
              />
            </div>
            <SourceStrip sources={exchange.sources} />
          </div>
        ))}

        {isWorking && pendingPrompt ? (
          <>
            <RequestHeader
              attachments={pendingPrompt.attachments}
              onTrace={
                canViewTraces
                  ? () => setTraceTarget({
                      exchangeId: activeSession?.exchanges.at(-1)?.id ?? "",
                      prompt: pendingPrompt.prompt,
                      traceId: null,
                    })
                  : undefined
              }
              prompt={pendingPrompt.prompt}
            />
            {pendingCalls.length > 0 && !pendingText && !pendingVisual ? (
              <ChatToolCalls calls={pendingCalls} thinking />
            ) : null}
            {pendingText ? (
              <div className="rounded-2xl bg-white p-4 ring-1 ring-slate-200 dark:bg-zinc-900 dark:ring-white/10">
                <div className="text-app font-normal text-black dark:text-white">
                  <MarkdownText content={pendingText} />
                </div>
                {pendingVisual ? (
                  <div className="mt-4 h-32 overflow-hidden rounded-xl bg-gradient-to-r from-slate-50 via-slate-100 to-slate-50" />
                ) : null}
              </div>
            ) : pendingVisual ? null : <ChatLoading steps={pendingSteps} />}
          </>
        ) : null}
      </div>
    </div>
  );
}
