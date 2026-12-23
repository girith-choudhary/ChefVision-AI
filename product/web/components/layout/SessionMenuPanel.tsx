"use client";

import type { useChatSession } from "@/components/home/use-chat-session";

export const PENDING_SESSION_KEY = "ctx11-open-session";

export default function SessionMenuPanel({
  onClose,
  onSelect,
  sessions,
}: {
  onClose: () => void;
  onSelect: (sessionId: string) => void;
  sessions: ReturnType<typeof useChatSession>["sessions"];
}) {
  return (
    <div className="text-scale-125 session-menu-panel app-scrollbar max-h-36 overflow-y-auto">
      {sessions.length === 0 ? (
        <p className="px-4 py-3 text-app text-slate-500 dark:text-zinc-400">No sessions yet</p>
      ) : (
        <ul>
          {sessions.map((session) => (
            <li key={session.id}>
              <button
                className={`flex w-full items-center justify-center px-4 py-1 text-center text-app leading-tight transition-colors ${
                  "text-slate-700 hover:bg-slate-50 dark:text-zinc-300 dark:hover:bg-white/10"
                }`}
                onClick={() => {
                  onSelect(session.id);
                  onClose();
                }}
                type="button"
              >
                <span className="truncate">{session.title}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
