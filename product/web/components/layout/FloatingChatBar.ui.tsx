"use client";

import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import AI_Prompt from "../kokonutui/ai-prompt";
import { WorkspacePicker } from "../shared/workspace-picker";
import { workspaceOptions } from "./workspace.data";

type FloatingChatBarProps = {
  activePage: string;
  onPageSelect: (value: string) => void;
  onSubmit: (value: string) => void;
  listening?: boolean;
  onListeningStop?: () => void;
  onMicClick?: () => void;
};

export default function FloatingChatBar({
  activePage,
  onPageSelect,
  listening,
  onListeningStop,
  onMicClick,
  onSubmit,
}: FloatingChatBarProps) {
  const [isMounted, setIsMounted] = useState(false);

  useEffect(() => {
    setIsMounted(true);
  }, []);

  if (!isMounted) return null;

  return createPortal(
    <div
      aria-label="Floating chat"
      className="pointer-events-none fixed inset-x-0 bottom-0 z-[100] px-4 pb-1"
    >
      <div className="pointer-events-auto mx-auto flex w-full max-w-3xl justify-center">
        <AI_Prompt
          commands={[]}
          headerText=""
          instanceId="floating-ai-prompt"
          leadingControl={
            <WorkspacePicker
              instanceId="workspace-picker"
              onChange={onPageSelect}
              options={workspaceOptions}
              value={activePage}
            />
          }
          listening={listening}
          onListeningStop={onListeningStop}
          onMicClick={onMicClick}
          onSubmit={(value) => {
            onSubmit(value);
          }}
          placeholder="Ask anything"
        />
      </div>
    </div>,
    document.body
  );
}
