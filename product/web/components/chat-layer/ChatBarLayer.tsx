"use client";

import { useEffect, useState } from "react";
import { createPortal } from "react-dom";

import FloatingChatBar from "@/components/layout/FloatingChatBar.ui";
import type { PromptAttachment } from "@/components/kokonutui/ai-prompt";
import type { ToolCallItem } from "@/components/kokonutui/ai-tool-calls";

type ChatBarLayerProps = {
  onSubmit: (value: string, attachments: PromptAttachment[]) => void;
  listening?: boolean;
  onListeningStop?: () => void;
  onMicClick?: () => void;
};

export default function ChatBarLayer({
  onSubmit,
  listening,
  onListeningStop,
  onMicClick,
}: ChatBarLayerProps) {
  const [isMounted, setIsMounted] = useState(false);

  useEffect(() => {
    setIsMounted(true);
  }, []);

  if (!isMounted) return null;

  return createPortal(
    <div aria-label="Chat layer" className="pointer-events-none fixed inset-0 z-[100]">
      <FloatingChatBar
        listening={listening}
        onListeningStop={onListeningStop}
        onMicClick={onMicClick}
        onSubmit={onSubmit}
      />
    </div>,
    document.body,
  );
}
