"use client";

import {
  ArrowRight,
  BadgeCheck,
  Check,
  ChevronDown,
  CircleAlert,
  Link2,
  PackageCheck,
  Play,
  Plus,
  Send,
  ShieldCheck,
  Sparkles,
  Users,
  X,
} from "lucide-react";
import { useState } from "react";
import { motion } from "motion/react";
import AIToolCalls, { type ToolCallItem } from "@/components/kokonutui/ai-tool-calls";
import { cn } from "@/lib/utils";

export type ChatSource = {
  id: string;
  domain: string;
  title: string;
  quote: string;
};

export type ChatApproval = {
  id: string;
  title: string;
  detail: string;
  destructive?: boolean;
};

export type ChatDraft = {
  id: string;
  recipient: string;
  body: string;
};

export type ChatRedaction = {
  id: string;
  label: string;
  masked: string;
};

export type ChatBranch = {
  id: string;
  label: string;
  content: string;
};

export type ChatAction =
  | { kind: "order"; id: string; stage: string; progress: number; items: string[] }
  | { kind: "schedule"; id: string; day: string; shifts: { name: string; time: string; station: string }[] }
  | { kind: "post"; id: string; channel: string; content: string }
  | { kind: "checkout"; id: string; total: string; terms: string };

export function ChatTopBar({
  contextUsed,
  onCompact,
}: {
  contextUsed: number;
  onCompact: () => void;
}) {
  return (
    <div className="flex shrink-0 items-center gap-3 border-b border-slate-100 bg-white/80 px-4 py-2.5 backdrop-blur">
      <div className="flex min-w-0 items-center gap-2">
        <span className="flex size-7 items-center justify-center rounded-lg bg-slate-900 text-white">
          <Sparkles className="size-3.5" />
        </span>
        <span className="truncate text-sm font-semibold text-slate-900">Operator AI</span>
      </div>

      <div className="ml-auto flex items-center gap-2">
        <div className="hidden min-w-36 items-center gap-2 rounded-lg bg-slate-50 px-2.5 py-1.5 sm:flex">
          <div className="h-1.5 w-16 overflow-hidden rounded-full bg-slate-200">
            <div
              className={cn(
                "h-full rounded-full transition-all duration-300",
                contextUsed > 85 ? "bg-rose-500" : contextUsed > 65 ? "bg-amber-500" : "bg-emerald-500"
              )}
              style={{ width: `${contextUsed}%` }}
            />
          </div>
          <span className="text-app font-semibold text-slate-600 tabular-nums">{contextUsed}%</span>
        </div>
        <button
          className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-semibold text-slate-700 transition-colors hover:bg-slate-50"
          onClick={onCompact}
          type="button"
        >
          Compact
        </button>
      </div>
    </div>
  );
}

type ChatStep = {
  id: string;
  label: string;
  status: "running" | "done" | "error";
  detail?: string[];
};

export function ChatLoading({ steps }: { steps: ChatStep[] }) {
  if (steps.length === 0) return null;

  return (
    <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-3 dark:border-white/10 dark:bg-zinc-900">
      <div className="space-y-2">
        {steps.map((step) => (
          <div className="flex items-center gap-2" key={step.id}>
            <span
              className={cn(
                "flex size-4 items-center justify-center rounded-full",
                step.status === "done"
                  ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-400/15 dark:text-emerald-300"
                  : step.status === "running"
                    ? "bg-amber-100 text-amber-700 dark:bg-amber-400/15 dark:text-amber-300"
                    : "bg-slate-100 text-slate-400 dark:bg-white/10 dark:text-zinc-400"
              )}
            >
              {step.status === "done" ? <Check className="size-2.5" /> : <Play className="size-2" />}
            </span>
            <span className="text-sm text-slate-700 dark:text-zinc-200">{step.label}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

export function ChatToolCalls({
  calls,
  thinking,
}: {
  calls: ToolCallItem[];
  thinking: boolean;
}) {
  return <AIToolCalls className="max-w-none" calls={calls} prompt="" answer={thinking ? null : ""} />;
}

export function SourceStrip({ sources }: { sources: ChatSource[] }) {
  const [openId, setOpenId] = useState<string | null>(null);
  const source = sources.find((item) => item.id === openId);

  if (sources.length === 0) return null;

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap gap-1.5">
        {sources.map((item, index) => (
          <button
            className={cn(
              "flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs transition-colors",
              openId === item.id ? "border-emerald-200 bg-emerald-50 text-emerald-800" : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
            )}
            key={item.id}
            onClick={() => setOpenId((current) => (current === item.id ? null : item.id))}
            type="button"
          >
            <span className="flex size-4 items-center justify-center rounded-full bg-slate-900 text-app font-semibold text-white">{index + 1}</span>
            {item.domain}
          </button>
        ))}
      </div>
      {source ? (
        <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-sm leading-relaxed text-slate-700">
          {source.quote}
        </div>
      ) : null}
    </div>
  );
}

export function ApprovalCard({
  approval,
  onDecide,
}: {
  approval: ChatApproval;
  onDecide: (approved: boolean) => void;
}) {
  const [holding, setHolding] = useState(false);

  const startHold = () => {
    if (!approval.destructive) return;
    setHolding(true);
    window.setTimeout(() => {
      setHolding(false);
      onDecide(true);
    }, 700);
  };

  return (
    <div className="rounded-xl border border-amber-200 bg-amber-50 p-3">
      <div className="flex items-center gap-2 text-sm font-semibold text-amber-900">
        <ShieldCheck className="size-4" />
        {approval.title}
      </div>
      <p className="mt-1 text-sm text-amber-900/80">{approval.detail}</p>
      <div className="mt-3 flex gap-2">
        <button
          className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-slate-800"
          onClick={() => onDecide(true)}
          onPointerDown={startHold}
          onPointerUp={() => setHolding(false)}
          type="button"
        >
          {holding ? "Hold…" : "Allow"}
        </button>
        <button
          className="rounded-lg border border-amber-200 bg-white px-3 py-1.5 text-xs font-semibold text-amber-900 transition-colors hover:bg-amber-100"
          onClick={() => onDecide(false)}
          type="button"
        >
          Deny
        </button>
      </div>
    </div>
  );
}

export function DraftSendCard({
  draft,
  onSend,
}: {
  draft: ChatDraft;
  onSend: () => void;
}) {
  const [sent, setSent] = useState(false);

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-3">
      <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
        <Send className="size-4 text-emerald-600" />
        {draft.recipient}
      </div>
      <p className="mt-2 line-clamp-3 whitespace-pre-line text-sm text-slate-700">{draft.body}</p>
      <div className="mt-3 flex gap-2">
        <button
          className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-slate-800"
          onClick={() => {
            setSent(true);
            onSend();
          }}
          type="button"
        >
          {sent ? "Sent" : "Send"}
        </button>
        {sent ? (
          <button className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700 transition-colors hover:bg-slate-50" type="button">
            Undo
          </button>
        ) : null}
      </div>
    </div>
  );
}

export function RedactionStrip({ redactions }: { redactions: ChatRedaction[] }) {
  if (redactions.length === 0) return null;

  return (
    <div className="flex flex-wrap gap-1.5">
      {redactions.map((item) => (
        <span className="flex items-center gap-1.5 rounded-full bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-600" key={item.id}>
          <ShieldCheck className="size-3" />
          {item.label} · {item.masked}
        </span>
      ))}
    </div>
  );
}

export function BranchSwitcher({
  branches,
  activeId,
  onSelect,
}: {
  branches: ChatBranch[];
  activeId: string;
  onSelect: (id: string) => void;
}) {
  if (branches.length < 2) return null;

  return (
    <div className="inline-flex rounded-lg bg-slate-100 p-0.5">
      {branches.map((branch) => (
        <button
          className={cn(
            "rounded-md px-2.5 py-1 text-xs font-semibold transition-colors",
            activeId === branch.id ? "bg-white text-slate-900 shadow-sm" : "text-slate-600 hover:text-slate-900"
          )}
          key={branch.id}
          onClick={() => onSelect(branch.id)}
          type="button"
        >
          {branch.label}
        </button>
      ))}
    </div>
  );
}

export function TokenAlternatives() {
  const alternatives = [
    { token: "drop", score: 0.38 },
    { token: "decline", score: 0.24 },
    { token: "fall", score: 0.18 },
  ];

  return (
    <div className="flex flex-wrap gap-1.5">
      {alternatives.map((item) => (
        <span className="rounded-md border border-slate-200 bg-white px-2 py-1 text-xs text-slate-600" key={item.token}>
          {item.token} · {(item.score * 100).toFixed(0)}%
        </span>
      ))}
    </div>
  );
}

export function ActionAnswer({ action }: { action: ChatAction }) {
  if (action.kind === "order") {
    return (
      <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-3">
        <div className="flex items-center gap-2 text-sm font-semibold text-emerald-900">
          <PackageCheck className="size-4" />
          Order {action.id} · {action.stage}
        </div>
        <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-emerald-100">
          <div className="h-full rounded-full bg-emerald-500" style={{ width: `${action.progress}%` }} />
        </div>
        <div className="mt-2 flex flex-wrap gap-1.5">
          {action.items.map((item) => (
            <span className="rounded-full bg-white px-2 py-0.5 text-xs text-emerald-800" key={item}>{item}</span>
          ))}
        </div>
      </div>
    );
  }

  if (action.kind === "schedule") {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-3">
        <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
          <Users className="size-4 text-indigo-600" />
          {action.day}
        </div>
        <div className="mt-2 space-y-1">
          {action.shifts.map((shift) => (
            <div className="flex items-center justify-between gap-3 rounded-lg bg-slate-50 px-3 py-2 text-sm" key={shift.name}>
              <span className="font-medium text-slate-800">{shift.name}</span>
              <span className="text-slate-500">{shift.time}</span>
              <span className="text-slate-500">{shift.station}</span>
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (action.kind === "post") {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-3">
        <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
          <BadgeCheck className="size-4 text-sky-600" />
          {action.channel}
        </div>
        <p className="mt-2 text-sm text-slate-700">{action.content}</p>
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-3">
      <div className="text-sm font-semibold text-slate-900">{action.total}</div>
      <div className="text-xs text-slate-500">{action.terms}</div>
      <button className="mt-3 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-emerald-700" type="button">
        Pay now
      </button>
    </div>
  );
}

export function QueueStrip({
  queue,
  onRemove,
}: {
  queue: string[];
  onRemove: (index: number) => void;
}) {
  if (queue.length === 0) return null;

  return (
    <div className="mx-4 mb-2 flex flex-wrap items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 p-2">
      {queue.map((item, index) => (
        <span className="flex max-w-64 items-center gap-1.5 rounded-lg bg-white px-2 py-1 text-xs text-slate-700 ring-1 ring-slate-200" key={`${item}-${index}`}>
          <span className="truncate">{item}</span>
          <button onClick={() => onRemove(index)} type="button">
            <X className="size-3 text-slate-400" />
          </button>
        </span>
      ))}
      <span className="ml-auto text-app font-semibold text-slate-500">Queued</span>
    </div>
  );
}

export function MemoryRail({
  memories,
  onChange,
}: {
  memories: string[];
  onChange: (values: string[]) => void;
}) {
  const [value, setValue] = useState("");

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap gap-1.5">
        {memories.map((memory) => (
          <span className="flex items-center gap-1 rounded-full bg-slate-100 px-2 py-1 text-xs text-slate-700" key={memory}>
            {memory}
            <button onClick={() => onChange(memories.filter((item) => item !== memory))} type="button">
              <X className="size-3 text-slate-400" />
            </button>
          </span>
        ))}
      </div>
      <form
        className="flex gap-2"
        onSubmit={(event) => {
          event.preventDefault();
          if (!value.trim()) return;
          onChange([...memories, value.trim()]);
          setValue("");
        }}
      >
        <input
          className="w-full rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs text-slate-800 outline-none focus:border-emerald-500"
          onChange={(event) => setValue(event.target.value)}
          placeholder="Remember a preference"
          value={value}
        />
        <button className="rounded-lg bg-slate-900 px-2.5 py-1.5 text-xs font-semibold text-white" type="submit">
          <Plus className="size-3.5" />
        </button>
      </form>
    </div>
  );
}

export function ConnectRail() {
  const connections = [
    { name: "POS", status: "Connected" },
    { name: "Accounting", status: "Connected" },
    { name: "Vendors", status: "Needs review" },
  ];

  return (
    <div className="space-y-1.5">
      {connections.map((connection) => (
        <div className="flex items-center justify-between gap-2 rounded-lg bg-slate-50 px-3 py-2" key={connection.name}>
          <span className="text-sm font-medium text-slate-800">{connection.name}</span>
          <span className={cn("text-xs font-semibold", connection.status === "Connected" ? "text-emerald-600" : "text-amber-600")}>{connection.status}</span>
        </div>
      ))}
    </div>
  );
}

export function HandoffRail({ onHandoff }: { onHandoff: () => void }) {
  return (
    <button
      className="flex w-full items-center justify-between rounded-xl bg-slate-900 px-3 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-slate-800"
      onClick={onHandoff}
      type="button"
    >
      Hand off to manager
      <ArrowRight className="size-4" />
    </button>
  );
}
