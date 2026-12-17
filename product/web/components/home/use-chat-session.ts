"use client";

import { useEffect, useRef, useState } from "react";
import type { PromptAttachment } from "@/components/kokonutui/ai-prompt";
import type { ToolCallItem } from "@/components/kokonutui/ai-tool-calls";
import type { ChatSource } from "./chat-parts";
import { isUINode, type UINode } from "../ask/ui-node";
import { apiPost, apiRequest } from "@/lib/api";
import { AssistantVoiceClient, type AssistantVoiceState } from "@/lib/assistant-voice";

type UploadedDocumentResult = {
  id: number;
  filename: string;
  classification: string;
  classification_confidence: number;
  target_table: string | null;
  routing_error: string | null;
};

type ChatStep = {
  id: string;
  label: string;
  status: "running" | "done" | "error";
  detail?: string[];
};

export type ChatExchange = {
  // Two disjoint namespaces: server-owned exchanges carry the backend's
  // identity (`trace-…` / `conv-…`); optimistic in-flight ones mint
  // `local-…`. React keys derive from this, so the namespaces can never
  // collide the way the old positional `index + 1` ids did.
  id: string;
  prompt: string;
  traceId?: string | null;
  ui: UINode;
  attachments: PromptAttachment[];
  sources: ChatSource[];
  calls: ToolCallItem[];
};

export type ChatSession = {
  id: string;
  conversationId: string | null;
  title: string;
  startedAt: string;
  exchanges: ChatExchange[];
};

async function requestChatStream(
  message: string,
  pageId: string,
  sessionId: string | null,
  onDelta: (text: string) => void,
  onStep: (step: ChatStep) => void,
  onToolCall: (call: ToolCallItem) => void,
  onToolResult: (id: string, state: "output-available" | "output-error", result?: string, error?: string) => void,
  onVisualGenerating: () => void,
): Promise<{
  ui: UINode;
  sources: ChatSource[];
  traceId: string | null;
  conversationId: string | null;
}> {
  const res = await apiRequest("/assistant/chat/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
    body: JSON.stringify({ message, page_id: pageId, session_id: sessionId }),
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
  let traceId: string | null = null;
  let conversationId: string | null = null;
  let completed = false;
  let hasVisualUi = false;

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

    if (typeof value.error === "string") {
      // Failed runs finalize the trace server-side too; carry its id so the
      // trace view can bind the errored trace instead of guessing by prompt.
      const streamError = new Error(value.error) as Error & { traceId?: string };
      if (typeof value.trace_id === "string") streamError.traceId = value.trace_id;
      throw streamError;
    }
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
        throw new Error("Malformed assistant tool call event");
      }
      onToolCall({ id: call.id, tool: call.tool, state: "input-available" });
      return false;
    }
    if (typeof value.tool_result === "object" && value.tool_result !== null) {
      const result = value.tool_result as {
        id?: unknown;
        state?: unknown;
        result?: unknown;
        error?: unknown;
      };
      if (typeof result.id !== "string" || result.state !== "output-available" && result.state !== "output-error") {
        throw new Error("Malformed assistant tool result event");
      }
      onToolResult(
        result.id,
        result.state,
        typeof result.result === "string" ? result.result : undefined,
        typeof result.error === "string" ? result.error : undefined,
      );
      return false;
    }
    if (typeof value.ui === "object" && value.ui !== null) {
      renderUi = value.ui as UINode;
      if (Array.isArray(value.sources)) {
        sources = value.sources.filter((source): source is ChatSource => {
          return (
            typeof source === "object" &&
            source !== null &&
            "id" in source &&
            "domain" in source &&
            "title" in source &&
            "quote" in source
          );
        });
      }
      return false;
    }
    if (value.done === true) {
      if (isUINode(value.render_ui)) {
        renderUi = value.render_ui;
        hasVisualUi = true;
      } else if (typeof value.reply === "string" && value.reply.trim()) {
        renderUi = { component: "Text", content: value.reply, size: "sm" };
      }
      if (typeof value.trace_id === "string") {
        traceId = value.trace_id;
      }
      if (typeof value.conversation_id === "string") {
        conversationId = value.conversation_id;
      }
      return true;
    }
    return false;
  };

  while (true) {
    const { done, value } = await reader.read();
    buffer += decoder.decode(value, { stream: !done });

    let boundary = buffer.indexOf("\n\n");
    while (boundary !== -1) {
      const rawEvent = buffer.slice(0, boundary).trim();
      buffer = buffer.slice(boundary + 2);
      if (rawEvent) {
        const payload = rawEvent.replace(/^data:\s?/gm, "").trim();
        if (handleEvent(payload)) {
          if (!renderUi) {
            throw new Error("Assistant stream ended without UI");
          }
          return {
            ui:
              hasVisualUi && text
                ? {
                    component: "Stack",
                    direction: "col",
                    children: [
                      { component: "Text", content: text, size: "sm" },
                      renderUi,
                    ],
                  }
                : renderUi,
            sources,
            traceId,
            conversationId,
          };
        }
      }
      boundary = buffer.indexOf("\n\n");
    }
    if (done) break;
  }
  throw new Error("Assistant stream ended before completion");
}

async function requestAssistantUpload(file: File) {
  const body = new FormData();
  body.append("file", file, file.name);
  const response = await apiRequest("/assistant/upload", { method: "POST", body });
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

export function useChatSession(activePage = "home") {
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
  const [thinking, setThinking] = useState(false);
  const [pendingPrompt, setPendingPrompt] = useState<{ prompt: string; attachments: PromptAttachment[] } | null>(null);
  const [pendingText, setPendingText] = useState("");
  const [pendingCalls, setPendingCalls] = useState<ToolCallItem[]>([]);
  const [pendingSteps, setPendingSteps] = useState<ChatStep[]>([]);
  const [pendingVisual, setPendingVisual] = useState(false);
  const [listening, setListening] = useState(false);
  const [queue, setQueue] = useState<string[]>([]);
  const nextIdRef = useRef(0);
  const voiceClientRef = useRef<AssistantVoiceClient | null>(null);
  const voiceIdRef = useRef(0);
  const voiceSessionIdRef = useRef<string | null>(null);
  const voicePromptRef = useRef("");
  const voiceCallsRef = useRef<ToolCallItem[]>([]);
  const voiceSourcesRef = useRef<ChatSource[]>([]);
  const conversationIdRef = useRef<string | null>(null);

  useEffect(() => () => voiceClientRef.current?.stop(), []);

  useEffect(() => {
    let cancelled = false;

    type SessionTurnPayload = {
      trace_id?: unknown;
      input?: { content?: unknown } | null;
      output?: { content?: unknown } | null;
    };

    // One persisted server turn → one exchange. The exchange id comes from
    // the server's trace id; turns without a usable trace id fall back to a
    // stable conversation-position id.
    const exchangeFromTurn = (conversationId: string, turnIndex: number, turn: SessionTurnPayload): ChatExchange | null => {
      const prompt = typeof turn.input?.content === "string" ? turn.input.content : "";
      const response = typeof turn.output?.content === "string" ? turn.output.content : "";
      if (!response) return null;
      const traceId = typeof turn.trace_id === "string" && turn.trace_id ? turn.trace_id : null;
      return {
        id: traceId ? `trace-${traceId}` : `conv-${conversationId}-${turnIndex}`,
        prompt,
        traceId,
        ui: { component: "Text", content: response, size: "base" } as UINode,
        attachments: [] as PromptAttachment[],
        sources: [] as ChatSource[],
        calls: [] as ToolCallItem[],
      };
    };

    const loadPersistedSessions = async () => {
      const response = await apiRequest("/assistant/sessions");
      if (!response.ok) return;
      const payload = await response.json() as Array<{
        id?: unknown;
        title?: unknown;
        created_at?: unknown;
        trace_id?: unknown;
        turns?: SessionTurnPayload[] | null;
        input?: { content?: unknown } | null;
        output?: { content?: unknown } | null;
      }>;
      if (cancelled || !Array.isArray(payload)) return;

      const persisted = payload
        .filter((item) => typeof item.id === "string")
        .map((item) => {
          const conversationId = item.id as string;
          // Full transcript when the backend exposes turns; otherwise fall
          // back to the legacy single latest-turn fields.
          const turns: SessionTurnPayload[] = Array.isArray(item.turns) && item.turns.length > 0
            ? item.turns
            : (item.input || item.output)
              ? [{ trace_id: item.trace_id, input: item.input, output: item.output }]
              : [];
          return {
            id: `persisted-${conversationId}`,
            conversationId,
            title: typeof item.title === "string" && item.title.trim() ? item.title : "New session",
            startedAt: typeof item.created_at === "string" ? item.created_at : new Date().toISOString(),
            exchanges: turns
              .map((turn, turnIndex) => exchangeFromTurn(conversationId, turnIndex, turn))
              .filter((exchange): exchange is ChatExchange => exchange !== null),
          };
        });

      setSessions((current) => {
        const localByConversation = new Map<string, ChatSession>();
        const localWithoutConversation: ChatSession[] = [];
        const persistedByConversation = new Map<string, ChatSession>();

        for (const item of current) {
          if (!item.conversationId) {
            localWithoutConversation.push(item);
          } else if (!localByConversation.has(item.conversationId)) {
            localByConversation.set(item.conversationId, item);
          }
        }

        for (const item of persisted) {
          if (!persistedByConversation.has(item.conversationId)) {
            persistedByConversation.set(item.conversationId, item);
          }
        }

        const merged: ChatSession[] = [...localWithoutConversation];
        for (const [conversationId, local] of localByConversation) {
          const persistedSession = persistedByConversation.get(conversationId);
          if (!persistedSession) {
            merged.push(local);
            continue;
          }
          // The live session wins for freshness (title, pending state), but
          // the server owns the full transcript: reconcile the two exchange
          // lists by id so reloaded history survives alongside this session's
          // turns. Committed local exchanges carry server trace ids, so they
          // replace their persisted counterparts instead of duplicating them.
          const byId = new Map(persistedSession.exchanges.map((exchange) => [exchange.id, exchange]));
          for (const exchange of local.exchanges) byId.set(exchange.id, exchange);
          merged.push({ ...local, exchanges: [...byId.values()] });
        }
        for (const item of persistedByConversation.values()) {
          if (item.conversationId !== null && !localByConversation.has(item.conversationId)) {
            merged.push(item);
          }
        }
        return merged.sort((left, right) => right.startedAt.localeCompare(left.startedAt));
      });
    };

    void loadPersistedSessions().catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, []);

  const resetVoicePending = () => {
    setThinking(false);
    setPendingPrompt(null);
    setPendingText("");
    setPendingCalls([]);
    setPendingSteps([]);
    setPendingVisual(false);
  };

  const upsertSession = (sessionId: string, exchange: ChatExchange, conversationId: string | null) => {
    setSessions((current) => current.map((item) => {
      if (item.id !== sessionId) return item;
      // Reconciliation is idempotent: committing an id that is already in the
      // session replaces that record instead of duplicating it.
      const existingIndex = item.exchanges.findIndex((existing) => existing.id === exchange.id);
      return {
        ...item,
        conversationId,
        exchanges: existingIndex === -1
          ? [...item.exchanges, exchange]
          : item.exchanges.map((existing, exchangeIndex) => exchangeIndex === existingIndex ? exchange : existing),
      };
    }));
  };

  const updateSessionTitle = (conversationId: string, title: string) => {
    setSessions((current) => current.map((item) => item.conversationId === conversationId ? {
      ...item,
      title,
    } : item));
  };

  const inferTitleInParallel = (conversationId: string) => {
    void apiPost<{ id?: unknown; title?: unknown }>(`/assistant/sessions/${conversationId}/infer-title`)
      .then((payload) => {
        if (typeof payload.id === "string" && typeof payload.title === "string" && payload.title.trim()) {
          updateSessionTitle(payload.id, payload.title.trim());
        }
      })
      .catch(() => undefined);
  };

  const finishVoiceExchange = (content: string, tone: "default" | "danger" = "default") => {
    if (voiceSessionIdRef.current) {
      upsertSession(voiceSessionIdRef.current, {
        id: `local-${voiceIdRef.current}`,
        prompt: voicePromptRef.current,
        ui: { component: "Text", content, size: "base", tone },
        attachments: [],
        sources: voiceSourcesRef.current,
        calls: voiceCallsRef.current,
      }, null);
    }
    resetVoicePending();
    voicePromptRef.current = "";
    voiceCallsRef.current = [];
    voiceSourcesRef.current = [];
  };

  const beginVoiceTurn = (prompt: string) => {
    nextIdRef.current += 1;
    voiceIdRef.current = nextIdRef.current;
    const sessionId = `session-${nextIdRef.current}`;
    voiceSessionIdRef.current = sessionId;
    setSessions((current) => [
      {
        id: sessionId,
        conversationId: null,
        title: prompt,
        startedAt: new Date().toISOString(),
        exchanges: [],
      },
      ...current,
    ]);
    setActiveSessionId(sessionId);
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

    // Flip the listening UI on in the press gesture itself, before the mic
    // prompt and socket setup run. The voice client keeps it on once capture
    // starts; a failure rolls it back below so a slow device no longer looks
    // like a dead button (iOS Safari can take seconds to settle).
    setListening(true);

    const client = new AssistantVoiceClient({
      onStateChange: (state: AssistantVoiceState) => {
        if (state === "listening") setListening(true);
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
        voiceCallsRef.current.push({ id: call.id, tool: call.tool, state: "input-available" });
        setPendingCalls([...voiceCallsRef.current]);
      },
      onToolResult: ({ id, state, result, error, sources }) => {
        const index = voiceCallsRef.current.findIndex((item) => item.id === id);
        if (index !== -1) {
          voiceCallsRef.current[index] = { ...voiceCallsRef.current[index], state, result, error };
          setPendingCalls([...voiceCallsRef.current]);
        }
        if (Array.isArray(sources)) {
          voiceSourcesRef.current.push(...sources.filter((source): source is ChatSource => {
            return (
              typeof source === "object" && source !== null && "id" in source && "domain" in source && "title" in source && "quote" in source
            );
          }));
        }
      },
      onTurnComplete: finishVoiceExchange,
      onError: (message) => finishVoiceExchange(message, "danger"),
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
      // A user-initiated stop while connecting just rolls the UI back.
      if (error instanceof Error && error.name === "AbortError") return;
      beginVoiceTurn("Voice session");
      finishVoiceExchange(error instanceof Error ? error.message : "Microphone access failed.", "danger");
    }
  };

  const submit = async (value: string, attachments: PromptAttachment[] = []) => {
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
    const existingSession = sessions.find((item) => item.id === activeSessionId);
    const sessionId = activeSessionId ?? `session-${id}`;
    if (!activeSessionId) {
      setSessions((current) => [
        {
          id: sessionId,
          conversationId: null,
          title: "New session",
          startedAt: new Date().toISOString(),
          exchanges: [],
        },
        ...current,
      ]);
    }
    setActiveSessionId(sessionId);
    const calls: ToolCallItem[] = [];
    const appendExchange = (ui: UINode, sources: ChatSource[], traceId: string | null = null, conversationId: string | null = null) => {
      // Swap the optimistic record for the server's version: the committed
      // exchange carries the backend's identity (trace id first, then
      // conversation id) and only falls back to the local id when the server
      // could not name the turn.
      const confirmedId = traceId
        ? `trace-${traceId}`
        : conversationId
          ? `conv-${conversationId}`
          : `local-${id}`;
      upsertSession(sessionId, {
        id: confirmedId,
        prompt: value,
        traceId,
        ui,
        attachments,
        sources,
        calls,
      }, conversationId);
      setThinking(false);
      setPendingPrompt(null);
      setPendingVisual(false);
    };
    let documentContext = "";
    if (attachments.length > 0) {
      try {
        const processed = await Promise.all(attachments.map((attachment) => requestAssistantUpload(attachment.file)));
        documentContext = [
          "",
          "",
          "[Attached document processing]",
          ...processed.map((document) => `${document.filename}: ${document.classification}${document.target_table ? ` → ${document.target_table}` : " → as-is"}`),
        ].join("\n");
      } catch (error) {
        appendExchange({
          component: "Text",
          content: error instanceof Error ? error.message : "Document processing failed.",
          size: "sm",
          tone: "danger",
        }, []);
        return;
      }
    }

    try {
      const { ui, sources, traceId, conversationId } = await requestChatStream(
        value + documentContext,
        activePage === "home" ? "all" : activePage,
        conversationIdRef.current,
        setPendingText,
        (step) => setPendingSteps((current) => [...current.filter((item) => item.id !== step.id), step]),
        (call) => {
          calls.push(call);
          setPendingCalls([...calls]);
        },
        (callId, state, result, error) => {
          const index = calls.findIndex((call) => call.id === callId);
          if (index === -1) throw new Error(`Unknown assistant tool call: ${callId}`);
          calls[index] = { ...calls[index], state, result, error };
          setPendingCalls([...calls]);
        },
        () => setPendingVisual(true),
      );
      const isFirstTurnInConversation = Boolean(conversationId && !conversationIdRef.current);
      conversationIdRef.current = conversationId;
      appendExchange(ui, sources, traceId, conversationId);
      if (isFirstTurnInConversation && conversationId) inferTitleInParallel(conversationId);
    } catch (error) {
      const traceId = (error as { traceId?: string } | null)?.traceId ?? null;
      appendExchange({
        component: "Text",
        content: error instanceof Error ? error.message : "Assistant request failed.",
        size: "sm",
        tone: "danger",
      }, [], traceId);
    } finally {
      setThinking(false);
      setPendingPrompt(null);
      setPendingText("");
      setPendingCalls([]);
      setPendingSteps([]);
    }
  };

  return {
    sessions,
    activeSessionId,
    activeSession: sessions.find((item) => item.id === activeSessionId),
    latestExchange: sessions.find((item) => item.id === activeSessionId)?.exchanges.at(-1),
    selectSession: (sessionId: string) => {
      setActiveSessionId(sessionId);
      conversationIdRef.current = sessions.find((item) => item.id === sessionId)?.conversationId ?? null;
    },
    thinking,
    pendingPrompt,
    pendingText,
    pendingCalls,
    pendingSteps,
    pendingVisual,
    listening,
    queue,
    submit,
    startVoiceSession,
    stopVoiceSession,
    removeFromQueue: (index: number) => setQueue((current) => current.filter((_, itemIndex) => itemIndex !== index)),
  };
}
