"use client";

import { useEffect, useRef, useState } from "react";
import { FileText, Sparkles } from "lucide-react";
import type { PromptAttachment } from "@/components/kokonutui/ai-prompt";
import type { ToolCallItem } from "@/components/kokonutui/ai-tool-calls";
import { ChatLoading, ChatToolCalls, QueueStrip } from "./chat-parts";
import RenderNode from "../ask/RenderNode";
import MarkdownText from "../ask/MarkdownText";
import type { ChatExchange } from "./use-chat-session";

type ChatPaneProps = {
  exchanges: ChatExchange[];
  thinking: boolean;
  pendingPrompt: { prompt: string; attachments: PromptAttachment[] } | null;
  pendingText: string;
  pendingCalls: ToolCallItem[];
  pendingSteps: { id: string; label: string; status: "running" | "done" | "error"; detail?: string[] }[];
  pendingVisual: boolean;
  queue: string[];
  onSubmit: (value: string) => void;
  onRemoveFromQueue: (index: number) => void;
};

const formatFileSize = (bytes: number) => {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
};

function ImageAttachmentPreview({ attachment }: { attachment: PromptAttachment }) {
  const [url, setUrl] = useState<string | null>(null);

  useEffect(() => {
    const objectUrl = URL.createObjectURL(attachment.file);
    setUrl(objectUrl);
    return () => URL.revokeObjectURL(objectUrl);
  }, [attachment.file]);

  if (!url) {
    return <div className="size-24 animate-pulse rounded-xl bg-slate-100" />;
  }

  return (
    <img
      alt={attachment.file.name}
      className="size-24 rounded-xl object-cover ring-1 ring-slate-200"
      src={url}
    />
  );
}

function UserMessage({
  prompt,
  attachments,
}: {
  prompt: string;
  attachments: PromptAttachment[];
}) {
  const images = attachments.filter((attachment) => attachment.file.type.startsWith("image/"));
  const files = attachments.filter((attachment) => !attachment.file.type.startsWith("image/"));

  return (
    <div className="ml-auto flex w-fit max-w-[85%] flex-col items-end gap-2">
      {images.length > 0 ? (
        <div className="flex max-w-full flex-wrap justify-end gap-2">
          {images.map((attachment) => (
            <ImageAttachmentPreview attachment={attachment} key={attachment.id} />
          ))}
        </div>
      ) : null}

      {files.length > 0 ? (
        <div className="flex max-w-full flex-wrap justify-end gap-2">
          {files.map((attachment) => (
            <span
              className="flex max-w-56 items-center gap-2 rounded-xl bg-white py-2 pr-3 pl-2 text-sm text-slate-800 ring-1 ring-slate-200"
              key={attachment.id}
            >
              <FileText aria-hidden="true" className="size-4 shrink-0 text-slate-500" />
              <span className="min-w-0 leading-tight">
                <span className="block truncate">{attachment.file.name}</span>
                <span className="block text-[11px] text-slate-500 tabular-nums">{formatFileSize(attachment.file.size)}</span>
              </span>
            </span>
          ))}
        </div>
      ) : null}

      {prompt ? (
        <p className="rounded-2xl rounded-br-md bg-white px-3.5 py-2 text-sm text-slate-800">{prompt}</p>
      ) : null}
    </div>
  );
}

export default function ChatPane({
  exchanges,
  thinking,
  pendingPrompt,
  pendingText,
  pendingCalls,
  pendingSteps,
  pendingVisual,
  queue,
  onSubmit,
  onRemoveFromQueue,
}: ChatPaneProps) {
  const scrollRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    window.scrollTo({ top: document.documentElement.scrollHeight, behavior: "smooth" });
  }, [exchanges, thinking, pendingPrompt, pendingCalls, pendingSteps, pendingText]);

  return (
    <div className="flex flex-col">
      <div ref={scrollRef} className="flex-1">
        <div className="mx-auto flex w-full max-w-3xl flex-col gap-6 px-4 py-6">
            {exchanges.map((exchange) => (
              <div key={exchange.id} className="space-y-3">
                <UserMessage attachments={exchange.attachments} prompt={exchange.prompt} />
                <ChatToolCalls calls={exchange.calls} thinking={false} />
                <div className="max-w-full">
                  <RenderNode
                    node={exchange.ui}
                    onAction={(action, label) => onSubmit(label || action)}
                  />
                </div>
              </div>
            ))}

            {thinking && pendingPrompt ? (
              <>
                <UserMessage attachments={pendingPrompt.attachments} prompt={pendingPrompt.prompt} />
                {pendingCalls.length > 0 ? <ChatToolCalls calls={pendingCalls} thinking /> : null}
                {pendingText ? (
                  <div className="max-w-full space-y-3">
                    <div className="text-sm text-slate-800">
                      <MarkdownText content={pendingText} />
                    </div>
                    {pendingVisual ? (
                      <div className="w-full rounded-2xl bg-white p-4 ring-1 ring-slate-200">
                        <div className="flex items-center justify-between">
                          <div className="h-3 w-28 animate-pulse rounded-full bg-slate-100" />
                          <div className="h-3 w-16 animate-pulse rounded-full bg-slate-100" />
                        </div>
                        <div className="mt-5 h-32 overflow-hidden rounded-xl">
                          <div className="h-full w-full animate-pulse bg-gradient-to-r from-slate-50 via-slate-100 to-slate-50" />
                        </div>
                        <div className="mt-4 flex items-center gap-2 text-xs text-slate-500">
                          <Sparkles aria-hidden="true" className="size-3.5 text-slate-400" />
                          Generating visual…
                        </div>
                      </div>
                    ) : null}
                  </div>
                ) : pendingVisual ? null : <ChatLoading steps={pendingSteps} />}
              </>
            ) : null}
        </div>
      </div>
      <QueueStrip queue={queue} onRemove={onRemoveFromQueue} />
    </div>
  );
}
