"use client";

import type { PromptAttachment } from "../kokonutui/ai-prompt";
import AI_Prompt from "../kokonutui/ai-prompt";

type FloatingChatBarProps = {
  onSubmit: (value: string, attachments: PromptAttachment[]) => void;
  listening?: boolean;
  onListeningStop?: () => void;
  onMicClick?: () => void;
};

export default function FloatingChatBar({
  listening,
  onListeningStop,
  onMicClick,
  onSubmit,
}: FloatingChatBarProps) {
  return (
    <div className="pointer-events-auto absolute inset-x-0 bottom-0 px-4 pb-1">
      <div className="mx-auto flex w-full max-w-3xl justify-center">
        <AI_Prompt
          commands={[]}
          headerText=""
          instanceId="floating-ai-prompt"
          listening={listening}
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
