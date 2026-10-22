"use client";

import { useState } from "react";
import { Mic, Sparkles, type LucideIcon } from "lucide-react";

import FeedbackWidget from "../pages/feedback/FeedbackWidget";
import VoiceAiWidget from "../pages/voice-ai/VoiceAiWidget";

type FeedbackPage = { id: string; name: string } | null;

type FloatingActionsProps = {
  page?: FeedbackPage;
};

type PanelId = "feedback" | "voice";

/** Grouped floating actions (bottom right): feedback + voice AI. */
export default function FloatingActions({ page = null }: FloatingActionsProps) {
  const [panel, setPanel] = useState<PanelId | null>(null);

  const actions: Array<{ id: PanelId; label: string; icon: LucideIcon }> = [
    { id: "voice", label: "Voice AI", icon: Mic },
    { id: "feedback", label: "Send feedback", icon: Sparkles },
  ];

  if (panel) {
    return (
      <>
        <FeedbackWidget page={page} open={panel === "feedback"} onClose={() => setPanel(null)} />
        <VoiceAiWidget open={panel === "voice"} onClose={() => setPanel(null)} />
      </>
    );
  }

  return (
    <div className="fixed bottom-5 right-5 z-40 flex overflow-hidden rounded-full bg-slate-900 shadow-lg ring-1 ring-white/10">
      {actions.map((action, index) => (
        <button
          key={action.id}
          type="button"
          onClick={() => setPanel(action.id)}
          aria-label={action.label}
          title={action.label}
          className={`flex h-12 w-14 items-center justify-center text-white transition-colors hover:bg-slate-700 ${
            index > 0 ? "border-l border-white/15" : ""
          }`}
        >
          <action.icon className="h-5 w-5" />
        </button>
      ))}
    </div>
  );
}
