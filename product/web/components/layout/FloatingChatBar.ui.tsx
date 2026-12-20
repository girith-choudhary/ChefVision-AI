"use client";

import { Mic } from "lucide-react";

import type { PromptAttachment } from "../kokonutui/ai-prompt";
import AI_Prompt from "../kokonutui/ai-prompt";

type FloatingChatBarProps = {
  onSubmit: (value: string, attachments: PromptAttachment[]) => void;
  listening?: boolean;
  onListeningStop?: () => void;
  onMicClick?: () => void;
  onCameraClick?: () => void;
  incomingAttachment?: PromptAttachment | null;
  onIncomingAttachmentConsumed?: () => void;
};

export default function FloatingChatBar({
  listening,
  onListeningStop,
  onMicClick,
  onSubmit,
  onCameraClick,
  incomingAttachment,
  onIncomingAttachmentConsumed,
}: FloatingChatBarProps) {
  return (
    <div className="pointer-events-auto absolute inset-x-0 bottom-0 px-4 pb-3">
      <div className="mx-auto flex w-full max-w-3xl justify-center">
        <AI_Prompt
          commands={[]}
          headerText=""
          instanceId="floating-ai-prompt"
          incomingAttachment={incomingAttachment}
          onIncomingAttachmentConsumed={onIncomingAttachmentConsumed}
          listening={listening}
          onCameraClick={onCameraClick}
          onListeningStop={onListeningStop}
          onMicClick={onMicClick}
          onSubmit={(value, _model, options) => {
            onSubmit(value, options.attachments);
          }}
          placeholder="Ask anything"
        />
      </div>
    </div>
  );
}
