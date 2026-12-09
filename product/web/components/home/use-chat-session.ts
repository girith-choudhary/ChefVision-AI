"use client";

import { useEffect, useRef, useState } from "react";
import type { PromptAttachment } from "@/components/kokonutui/ai-prompt";
import type { ToolCallItem } from "@/components/kokonutui/ai-tool-calls";
import type { ChatSource } from "./chat-parts";
import { isUINode, type UINode } from "../ask/ui-node";
import { AssistantVoiceClient, type AssistantVoiceState } from "@/lib/assistant-voice";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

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
  id: number;
  prompt: string;
  ui: UINode;
  attachments: PromptAttachment[];
  sources: ChatSource[];
  calls: ToolCallItem[];
};

async function requestChatStream(
  message: string,
  pageId: string,
  onDelta: (text: string) => void,
  onStep: (step: ChatStep) => void,
  onToolCall: (call: ToolCallItem) => void,
  onToolResult: (id: string, state: "output-available" | "output-error", result?: string, error?: string) => void,
  onVisualGenerating: () => void,
): Promise<{ ui: UINode; sources: ChatSource[] }> {
  const res = await fetch(`${API_URL}/assistant/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
    body: JSON.stringify({ message, page_id: pageId === "home" ? "all" : pageId }),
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
  const response = await fetch(`${API_URL}/assistant/upload`, { method: "POST", body });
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
  const [exchanges, setExchanges] = useState<ChatExchange[]>([]);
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
  const voicePromptRef = useRef("");
  const voiceCallsRef = useRef<ToolCallItem[]>([]);
  const voiceSourcesRef = useRef<ChatSource[]>([]);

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
        ui: { component: "Text", content, size: "base", tone },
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
    const calls: ToolCallItem[] = [];
    const appendExchange = (ui: UINode, sources: ChatSource[]) => {
      setExchanges((current) => [...current, { id, prompt: value, ui, attachments, sources, calls }]);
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
      const { ui, sources } = await requestChatStream(
        value + documentContext,
        activePage,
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

  return {
    exchanges,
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
