"use client";

import { useEffect, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { Mic, X } from "lucide-react";
import AI_Voice from "../kokonutui/ai-voice";
import AILoadingState from "../kokonutui/ai-loading";
import AIToolCalls, { type ToolCallItem } from "../kokonutui/ai-tool-calls";

type Panel = "none" | "feedback" | "voice";
type VoicePhase = "recording" | "thinking" | "tools";

/** How long the "thinking" loader shows before the response, in ms. */
const THINKING_MS = 2000;

/** Demo pipeline shown after the take stops, until real tooling is wired. */
const VOICE_CALLS: ToolCallItem[] = [
  {
    id: "transcribe",
    tool: "transcribe_voice",
    running: "Transcribing your recording",
    done: "Transcribed",
    detail: "voice-note.webm",
    result: "12 words",
    duration: 900,
  },
  {
    id: "lookup",
    tool: "inventory_lookup",
    running: "Checking inventory",
    done: "Checked inventory",
    detail: "chicken breast · olive oil",
    result: "2 items",
    duration: 1100,
  },
  {
    id: "forecast",
    tool: "demand_forecast",
    running: "Forecasting Saturday",
    done: "Forecasted demand",
    detail: "320 covers",
    result: "+3.9% vs last week",
    duration: 1000,
  },
];

const VOICE_ANSWER =
  "Saturday is forecasting 320 covers (+3.9%). You're holding 12 lb of chicken — I'd order 30 lb from Premium Meats Co. at $6.20/lb before the 2 PM cutoff. Want me to draft the purchase order?";

/**
 * Bottom-right floating button group: feedback (Sparkles) and voice input
 * (Microphone). Each opens its own popover above the group.
 */
export default function FeedbackLauncher({
  pageId,
  pageName,
}: {
  pageId: string | null;
  pageName: string | null;
}) {
  const [openPanel, setOpenPanel] = useState<Panel>("none");
  const [voicePhase, setVoicePhase] = useState<VoicePhase>("recording");
  const toggle = (panel: Exclude<Panel, "none">) =>
    setOpenPanel((current) => {
      const next = current === panel ? "none" : panel;
      if (next === "voice") {
        setVoicePhase("recording");
      }
      return next;
    });

  // Thinking: a loader runs between the take stopping and the response.
  useEffect(() => {
    if (voicePhase !== "thinking") {
      return;
    }
    const id = setTimeout(() => setVoicePhase("tools"), THINKING_MS);
    return () => clearTimeout(id);
  }, [voicePhase, openPanel]);

  return (
    <>
      {/* Voice recorder popover */}
      <AnimatePresence>
        {openPanel === "voice" && (
          <motion.div
            animate={{ opacity: 1, y: 0, scale: 1 }}
            className="fixed bottom-5 right-5 z-50 w-[min(94vw,400px)]"
            exit={{ opacity: 0, y: 12, scale: 0.96 }}
            initial={{ opacity: 0, y: 12, scale: 0.96 }}
            transition={{ duration: 0.18, ease: [0.23, 1, 0.32, 1] }}
          >
            <div className="relative rounded-[24px] bg-white shadow-xl ring-1 ring-black/5">
              <button
                type="button"
                onClick={() => setOpenPanel("none")}
                aria-label="Close voice input"
                className="absolute right-3 top-3 z-10 rounded-md p-1 text-slate-400 transition-colors hover:bg-slate-100 hover:text-slate-700"
              >
                <X className="h-4 w-4" />
              </button>
              {voicePhase === "recording" ? (
                <AI_Voice
                  className="px-6"
                  autoStart
                  demo={false}
                  onStop={() => setVoicePhase("thinking")}
                />
              ) : voicePhase === "thinking" ? (
                <div className="p-5 pt-8">
                  <AILoadingState />
                </div>
              ) : (
                <div className="p-5 pt-8">
                  <AIToolCalls calls={VOICE_CALLS} answer={VOICE_ANSWER} />
                  <button
                    type="button"
                    onClick={() => setVoicePhase("recording")}
                    className="mt-4 flex h-11 w-full items-center justify-center gap-2 rounded-full bg-zinc-100 text-xs font-semibold text-slate-900 transition-colors hover:bg-zinc-200"
                  >
                    <Mic className="h-4 w-4" />
                    Follow up
                  </button>
                </div>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Feedback popover — removed; only voice input remains */}

      {/* Button group — hidden while a panel is open, so only one UI shows */}
      {openPanel === "none" && (
        <div className="fixed bottom-5 right-5 z-40 flex items-center gap-1 rounded-full bg-zinc-100 p-1 shadow-lg ring-1 ring-black/5">
          <button
            type="button"
            onClick={() => toggle("voice")}
            aria-label="Voice input"
            title="Voice input"
            className="flex h-9 w-9 items-center justify-center rounded-full bg-white text-slate-900 transition-colors hover:bg-slate-200"
          >
            <Mic className="h-5 w-5" />
          </button>
        </div>
      )}
    </>
  );
}
