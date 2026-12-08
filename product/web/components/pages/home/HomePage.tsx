"use client";

import { useEffect, useRef, useState } from "react";
import { FileText, Sparkles } from "lucide-react";
import AI_Prompt, { type PromptAttachment } from "@/components/kokonutui/ai-prompt";
import type { ToolCallItem } from "@/components/kokonutui/ai-tool-calls";
import { ChatLoading, ChatToolCalls, QueueStrip, type ChatSource } from "./chat-parts";
import RenderNode from "../../ask/RenderNode";
import { isUINode, type UINode } from "../../ask/ui-node";
import MarkdownText from "../../ask/MarkdownText";
import {
  AssistantVoiceClient,
  type AssistantVoiceState,
} from "@/lib/assistant-voice";

/** FastAPI server (product/api). Override with NEXT_PUBLIC_API_URL. */
const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

type UploadedDocumentResult = {
  id: number;
  filename: string;
  classification: string;
  classification_confidence: number;
  target_table: string | null;
  target_id: number | null;
  routing_error: string | null;
};

const STARTERS = [
  "What should I reorder today?",
  "Which recipes lost margin this week?",
  "Why did food cost spike on Tuesday?",
  "Summarize yesterday's count variances",
];

/** One streaming turn: POST /assistant/chat/stream (SSE) → UINode. */
async function requestChatStream(
  message: string,
  onDelta: (text: string) => void,
  onStep: (step: { id: string; label: string; status: "running" | "done" | "error"; detail?: string[] }) => void,
  onToolCall: (call: ToolCallItem) => void,
  onToolResult: (id: string, state: "output-available" | "output-error", result?: string, error?: string) => void,
  onVisualGenerating: () => void,
): Promise<{ ui: UINode; sources: ChatSource[] }> {
  const res = await fetch(`${API_URL}/assistant/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
    body: JSON.stringify({ message }),
  });
  if (!res.ok || !res.body) {
    let detail = `API responded ${res.status}`;
    try {
      const payload = await res.json();
      if (typeof payload.detail === "string") detail = payload.detail;
    } catch {}
    throw new Error(detail);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let text = "";
  let renderUi: UINode | null = null;
  let sources: ChatSource[] = [];
  let completed = false;

  const handleEvent = (raw: string): boolean => {
    if (raw === "[DONE]") {
      completed = true;
      return true;
    }

    let event: unknown;
    try {
      event = JSON.parse(raw);
    } catch (error) {
      throw new Error(`Malformed assistant event: ${error instanceof Error ? error.message : "unknown error"}`);
    }
    if (typeof event !== "object" || event === null) {
      throw new Error("Malformed assistant event: expected an object");
    }
    const value = event as Record<string, unknown>;

    if (typeof value.error === "string") throw new Error(value.error);
    if (value.visual_ui_generating === true) {
      onVisualGenerating();
      return false;
    }
    if (typeof value.delta === "string") {
      text += value.delta;
      onDelta(text);
      return false;
    }
    if (typeof value.step === "object" && value.step !== null) {
      const step = value.step as { id?: unknown; label?: unknown; status?: unknown; detail?: unknown };
      if (typeof step.id !== "string" || typeof step.label !== "string") {
        throw new Error("Malformed assistant step event");
      }
      if (step.status !== "running" && step.status !== "done" && step.status !== "error") {
        throw new Error("Malformed assistant step status");
      }
      onStep({
        id: step.id,
        label: step.label,
        status: step.status,
        detail: Array.isArray(step.detail)
          ? step.detail.filter((item): item is string => typeof item === "string")
          : undefined,
      });
      return false;
    }
    if (typeof value.tool_call === "object" && value.tool_call !== null) {
      const call = value.tool_call as { id?: unknown; tool?: unknown };
      if (typeof call.id !== "string" || typeof call.tool !== "string") {
        throw new Error("Malformed assistant tool_call event");
      }
      onToolCall({ id: call.id, tool: call.tool, state: "input-available" });
      return false;
    }
    if (typeof value.tool_result === "object" && value.tool_result !== null) {
      const result = value.tool_result as { id?: unknown; state?: unknown; result?: unknown; error?: unknown };
      if (typeof result.id !== "string" || (result.state !== "output-available" && result.state !== "output-error")) {
        throw new Error("Malformed assistant tool_result event");
      }
      onToolResult(
        result.id,
        result.state,
        typeof result.result === "string" ? result.result : undefined,
        typeof result.error === "string" ? result.error : undefined,
      );
      return false;
    }
    if (value.done !== true) return false;

    if (typeof value.reply !== "string" || !value.reply.trim()) {
      throw new Error("Assistant response did not contain a reply");
    }
    if (value.render_ui !== null && !isUINode(value.render_ui)) {
      throw new Error("Assistant response returned an invalid render_ui node");
    }
    if (!Array.isArray(value.sources)) {
      throw new Error("Assistant response did not contain sources");
    }
    sources = value.sources.map((source): ChatSource => {
      if (typeof source !== "object" || source === null) throw new Error("Malformed assistant source");
      const entry = source as Record<string, unknown>;
      if (
        typeof entry.id !== "string" ||
        typeof entry.domain !== "string" ||
        typeof entry.title !== "string" ||
        typeof entry.quote !== "string"
      ) {
        throw new Error("Malformed assistant source");
      }
      return { id: entry.id, domain: entry.domain, title: entry.title, quote: entry.quote };
    });
    text = value.reply;
    if (isUINode(value.render_ui)) renderUi = value.render_ui;
    onDelta(text);
    return false;
  };

  for (;;) {
    const { done, value } = await reader.read();
    if (value) {
      buffer += decoder.decode(value, { stream: true });
      let index: number;
      while ((index = buffer.indexOf("\n\n")) !== -1) {
        const chunk = buffer.slice(0, index).trim();
        buffer = buffer.slice(index + 2);
        const lines = chunk.split("\n").filter((line) => line.length > 0);
        if (lines.length !== 1 || !lines[0].startsWith("data: ")) {
          throw new Error("Malformed assistant stream chunk");
        }
        if (handleEvent(lines[0].slice(6).trim())) {
          reader.cancel().catch(() => {});
          if (!completed) throw new Error("Assistant stream ended without [DONE]");
        return {
          ui: renderUi ? {
            component: "Stack",
            direction: "col",
            children: [
              { component: "Text", content: text, size: "sm" },
              renderUi,
            ],
          } : { component: "Text", content: text, size: "sm" },
          sources,
        };
        }
      }
    }
    if (done) break;
  }
  throw new Error("Assistant stream ended before completion");
}

async function requestAssistantUpload(file: File) {
  const body = new FormData();
  body.append("file", file, file.name);
  const response = await fetch(`${API_URL}/assistant/upload`, {
    method: "POST",
    body,
  });
  if (!response.ok) {
    const detail = await response.json().catch(() => null);
    throw new Error(typeof detail?.detail === "string" ? detail.detail : `Document processing failed with status ${response.status}`);
  }
  const payload = await response.json();
  if (typeof payload?.id !== "number" || typeof payload?.filename !== "string" || typeof payload?.classification !== "string") {
    throw new Error("Document processing API returned an invalid response");
  }
  return payload as UploadedDocumentResult;
}

type Exchange = {
  id: number;
  prompt: string;
  ui: UINode;
  attachments: PromptAttachment[];
  sources: ChatSource[];
  calls: ToolCallItem[];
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
  const images = attachments.filter((attachment) =>
    attachment.file.type.startsWith("image/"),
  );
  const files = attachments.filter(
    (attachment) => !attachment.file.type.startsWith("image/"),
  );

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
                <span className="block text-[11px] text-slate-500 tabular-nums">
                  {formatFileSize(attachment.file.size)}
                </span>
              </span>
            </span>
          ))}
        </div>
      ) : null}

      {prompt ? (
        <p className="rounded-2xl rounded-br-md bg-white px-3.5 py-2 text-sm text-slate-800">
          {prompt}
        </p>
      ) : null}
    </div>
  );
}

export default function HomePage() {
  const [exchanges, setExchanges] = useState<Exchange[]>([]);
  const [thinking, setThinking] = useState(false);
  /** The message just sent — shown immediately while the reply is worked on. */
  const [pendingPrompt, setPendingPrompt] = useState<{
    prompt: string;
    attachments: PromptAttachment[];
  } | null>(null);
  const [pendingText, setPendingText] = useState("");
  const [pendingCalls, setPendingCalls] = useState<ToolCallItem[]>([]);
  const [pendingSteps, setPendingSteps] = useState<{ id: string; label: string; status: "running" | "done" | "error"; detail?: string[] }[]>([]);
  const [pendingVisual, setPendingVisual] = useState(false);
  const [listening, setListening] = useState(false);
  const [queue, setQueue] = useState<string[]>([]);
  const nextIdRef = useRef(0);
  const scrollRef = useRef<HTMLDivElement>(null);
  const voiceClientRef = useRef<AssistantVoiceClient | null>(null);
  const voiceIdRef = useRef(0);
  const voicePromptRef = useRef("");
  const voiceCallsRef = useRef<ToolCallItem[]>([]);
  const voiceSourcesRef = useRef<ChatSource[]>([]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [exchanges, thinking, pendingPrompt, pendingCalls, pendingSteps, pendingText]);

  useEffect(() => () => voiceClientRef.current?.stop(), []);

  const resetVoicePending = () => {
    setThinking(false);
    setPendingPrompt(null);
    setPendingText("");
    setPendingCalls([]);
    setPendingSteps([]);
    setPendingVisual(false);
  };

  const finishVoiceExchange = (content: string, tone: "default" | "danger" = "default") => {
    setExchanges((current) => [
      ...current,
      {
        id: voiceIdRef.current,
        prompt: voicePromptRef.current,
        ui: {
          component: "Text",
          content,
          size: "base",
          tone,
        },
        attachments: [],
        sources: voiceSourcesRef.current,
        calls: voiceCallsRef.current,
      },
    ]);
    resetVoicePending();
    voicePromptRef.current = "";
    voiceCallsRef.current = [];
    voiceSourcesRef.current = [];
  };

  const beginVoiceTurn = (prompt: string) => {
    nextIdRef.current += 1;
    voiceIdRef.current = nextIdRef.current;
    voicePromptRef.current = prompt;
    voiceCallsRef.current = [];
    voiceSourcesRef.current = [];
    setPendingPrompt({ prompt, attachments: [] });
    setThinking(true);
    setPendingText("");
    setPendingCalls([]);
    setPendingSteps([]);
    setPendingVisual(false);
  };

  const stopVoiceSession = () => {
    voiceClientRef.current?.stop();
    setListening(false);
  };

  const startVoiceSession = async () => {
    if (voiceClientRef.current?.isActive) return;

    const client = new AssistantVoiceClient(API_URL, {
      onStateChange: (state: AssistantVoiceState) => {
        if (state === "closed") setListening(false);
        if (state === "thinking") setThinking(true);
      },
      onTranscript: ({ text, isFinal }) => {
        if (isFinal && text.trim()) beginVoiceTurn(text);
      },
      onAssistantStep: (step) => {
        setPendingSteps((current) => [...current.filter((item) => item.id !== step.id), step]);
      },
      onAssistantDelta: (delta) => {
        setPendingText((current) => current + delta);
      },
      onToolCall: (call) => {
        voiceCallsRef.current.push({
          id: call.id,
          tool: call.tool,
          state: "input-available",
        });
        setPendingCalls([...voiceCallsRef.current]);
      },
      onToolResult: ({ id, state, result, error, sources }) => {
        const index = voiceCallsRef.current.findIndex((item) => item.id === id);
        if (index !== -1) {
          voiceCallsRef.current[index] = {
            ...voiceCallsRef.current[index],
            state,
            result,
            error,
          };
          setPendingCalls([...voiceCallsRef.current]);
        }
        if (Array.isArray(sources)) {
          voiceSourcesRef.current.push(...sources.filter((source): source is ChatSource => {
            return (
              typeof source === "object" &&
              source !== null &&
              "id" in source &&
              "domain" in source &&
              "title" in source &&
              "quote" in source
            );
          }));
        }
      },
      onTurnComplete: (reply) => {
        finishVoiceExchange(reply);
      },
      onError: (message) => {
        finishVoiceExchange(message, "danger");
      },
      onClose: () => {
        voiceClientRef.current = null;
        setListening(false);
        resetVoicePending();
      },
    });
    voiceClientRef.current = client;

    try {
      await client.start();
      setListening(true);
    } catch (error) {
      client.stop();
      voiceClientRef.current = null;
      setListening(false);
      beginVoiceTurn("Voice session");
      finishVoiceExchange(
        error instanceof Error ? error.message : "Microphone access failed.",
        "danger",
      );
    }
  };

  const handleSubmit = async (value: string, attachments: PromptAttachment[] = []) => {
    if (!value.trim()) return;
    if (thinking) {
      setQueue((current) => [...current, value]);
      return;
    }

    setPendingPrompt({ prompt: value, attachments });
    setThinking(true);
    setPendingText("");
    setPendingCalls([]);
    setPendingSteps([]);
    setPendingVisual(false);
    nextIdRef.current += 1;
    const id = nextIdRef.current;
    const calls: ToolCallItem[] = [];
    const appendExchange = (ui: UINode, sources: ChatSource[]) => {
      setExchanges((current) => [
        ...current,
        {
          id,
          prompt: value,
          ui,
          attachments,
          sources,
          calls,
        },
      ]);
      setThinking(false);
      setPendingPrompt(null);
      setPendingVisual(false);
    };
    const pushDelta = (text: string) => {
      setPendingText(text);
    };
    let documentContext = "";
    if (attachments.length > 0) {
      try {
        const processed = await Promise.all(attachments.map((attachment) => requestAssistantUpload(attachment.file)));
        documentContext = [
          "",
          "",
          "[Attached document processing]",
          ...processed.map((document) => (
            `${document.filename}: ${document.classification}${document.target_table ? ` → ${document.target_table}` : " → as-is"}`
          )),
        ].join("\n");
      } catch (error) {
        appendExchange({
          component: "Text",
          content:
            error instanceof Error
              ? error.message
              : "Document processing failed.",
          size: "sm",
          tone: "danger",
        }, []);
        return;
      }
    }

    try {
      const { ui, sources } = await requestChatStream(
        value + documentContext,
        pushDelta,
        (step) => setPendingSteps((current) => [...current.filter((item) => item.id !== step.id), step]),
        (call) => {
          calls.push(call);
          setPendingCalls([...calls]);
        },
        (callId, state, result, error) => {
          const index = calls.findIndex((call) => call.id === callId);
          if (index === -1) throw new Error(`Unknown assistant tool call: ${callId}`);
          calls[index] = {
            ...calls[index],
            state,
            result,
            error,
          };
          setPendingCalls([...calls]);
        },
        () => setPendingVisual(true),
      );
      appendExchange(ui, sources);
    } catch (error) {
      appendExchange({
        component: "Text",
        content: error instanceof Error ? error.message : "Assistant request failed.",
        size: "sm",
        tone: "danger",
      }, []);
    } finally {
      setThinking(false);
      setPendingPrompt(null);
      setPendingText("");
      setPendingCalls([]);
      setPendingSteps([]);
    }
  };

  return (
    <div className="flex h-full min-h-0 flex-col bg-white">
      <div className="flex min-h-0 flex-1">
        <div className="flex min-w-0 flex-1 flex-col">
          {exchanges.length === 0 && !thinking ? (
            <div className="flex min-h-0 flex-1 items-end px-4 pb-3">
              <div className="mx-auto grid w-full max-w-3xl grid-cols-1 gap-2 sm:grid-cols-2">
                {STARTERS.map((starter) => (
                  <button
                    key={starter}
                    type="button"
                    onClick={() => void handleSubmit(starter)}
                    className="flex items-center gap-2 rounded-xl bg-white px-3.5 py-3 text-left text-sm text-slate-700 ring-1 ring-slate-200 transition-colors hover:bg-slate-50 hover:text-slate-900"
                  >
                    <Sparkles aria-hidden="true" className="size-4 shrink-0 text-emerald-600" />
                    {starter}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div ref={scrollRef} className="min-h-0 flex-1 overflow-y-auto">
              <div className="mx-auto flex w-full max-w-3xl flex-col gap-6 px-4 py-6">
                {exchanges.map((exchange) => (
                  <div key={exchange.id} className="space-y-3">
                    <UserMessage attachments={exchange.attachments} prompt={exchange.prompt} />
                    <ChatToolCalls calls={exchange.calls} thinking={false} />
                    <div className="max-w-full">
                      <RenderNode
                        node={exchange.ui}
                        onAction={(action, label) => {
                          void handleSubmit(label || action);
                        }}
                      />
                    </div>
                  </div>
                ))}
                {thinking && pendingPrompt && (
                  <>
                    <UserMessage attachments={pendingPrompt.attachments} prompt={pendingPrompt.prompt} />
                    {pendingCalls.length > 0 ? (
                      <ChatToolCalls calls={pendingCalls} thinking />
                    ) : null}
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
                    ) : pendingVisual ? null : (
                      <ChatLoading steps={pendingSteps} />
                    )}
                  </>
                )}
              </div>
            </div>
          )}

          <QueueStrip queue={queue} onRemove={(index) => setQueue((current) => current.filter((_, itemIndex) => itemIndex !== index))} />

          <div className="flex shrink-0 justify-center px-4 pb-4">
            <AI_Prompt
              className="w-full max-w-3xl"
              commands={[
                { id: "reorder", label: "Reorder", description: "Draft a suggested order" },
                { id: "variance", label: "Variance", description: "Explain usage gaps" },
                { id: "recipe", label: "Recipe", description: "Cost or re-cost a dish" },
                { id: "report", label: "Report", description: "Summarize a period" },
              ]}
              headerText=""
              listening={listening}
              onListeningStop={stopVoiceSession}
              onMicClick={() => {
                if (listening) {
                  stopVoiceSession();
                  return;
                }
                void startVoiceSession();
              }}
              onSubmit={(value, _model, { attachments }) => {
                void handleSubmit(value, attachments);
              }}
              placeholder="Ask about stock, recipes, costs…"
            />
          </div>
        </div>

      </div>
    </div>
  );
}
