"use client";

import { useEffect, useState } from "react";
import { createPortal } from "react-dom";

import FloatingChatBar from "@/components/layout/FloatingChatBar.ui";
import { CameraBar } from "@/components/camera";
import type { PromptAttachment } from "@/components/kokonutui/ai-prompt";
import type { ToolCallItem } from "@/components/kokonutui/ai-tool-calls";

type ChatBarLayerProps = {
  onSubmit: (value: string, attachments: PromptAttachment[]) => void;
  listening?: boolean;
  onListeningStop?: () => void;
  onMicClick?: () => void;
  cameraMode?: boolean;
  onCameraClick?: () => void;
  cameraStarting?: boolean;
  onCameraCapture?: () => void;
  onCameraClose?: () => void;
  incomingAttachment?: PromptAttachment | null;
  onIncomingAttachmentConsumed?: () => void;
};

export default function ChatBarLayer({
  onSubmit,
  listening,
  onListeningStop,
  onMicClick,
  cameraMode,
  onCameraClick,
  cameraStarting,
  onCameraCapture,
  onCameraClose,
  incomingAttachment,
  onIncomingAttachmentConsumed,
}: ChatBarLayerProps) {
  const [isMounted, setIsMounted] = useState(false);

  useEffect(() => {
    setIsMounted(true);
  }, []);

  if (!isMounted) return null;

  return createPortal(
    <div aria-label="Chat layer" className="pointer-events-none fixed inset-0 z-[100]">
      {/* Braces are required here: without them the ternary is JSX *text*,
          so the raw code renders on screen and both bars mount together. */}
      {cameraMode ? (
        <CameraBar
          starting={Boolean(cameraStarting)}
          listening={listening}
          onCapture={onCameraCapture || (() => undefined)}
          onClose={onCameraClose || (() => undefined)}
          onListeningStop={onListeningStop}
          onMicClick={onMicClick}
        />
      ) : (
        <FloatingChatBar
          listening={listening}
          onCameraClick={onCameraClick}
          incomingAttachment={incomingAttachment}
          onIncomingAttachmentConsumed={onIncomingAttachmentConsumed}
          onListeningStop={onListeningStop}
          onMicClick={onMicClick}
          onSubmit={onSubmit}
        />
      )}
    </div>,
    document.body,
  );
}
