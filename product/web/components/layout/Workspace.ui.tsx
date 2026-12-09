"use client";

import ChatPane from "../home/ChatPane";
import { useChatSession } from "../home/use-chat-session";
import ObservabilityPage from "../data/ObservabilityPage";
import { pageComponents, type NavId } from "./workspace.data";

type AppWorkspaceProps = {
  initialPage?: NavId;
};

export default function AppWorkspace({ initialPage = "home" }: AppWorkspaceProps) {
  const chatSession = useChatSession();
  const isHome = initialPage === "home";

  return (
    <main className={`min-h-screen w-full px-4 py-6 sm:px-6 ${isHome ? "bg-chrome" : "bg-surface"}`}>
      {isHome ? (
        <ChatPane
          exchanges={chatSession.exchanges}
          thinking={chatSession.thinking}
          pendingPrompt={chatSession.pendingPrompt}
          pendingText={chatSession.pendingText}
          pendingCalls={chatSession.pendingCalls}
          pendingSteps={chatSession.pendingSteps}
          pendingVisual={chatSession.pendingVisual}
          queue={chatSession.queue}
          onSubmit={(value) => void chatSession.submit(value)}
          onRemoveFromQueue={chatSession.removeFromQueue}
        />
      ) : initialPage === "data.traces" || initialPage === "data.uptime" ? (
        <ObservabilityPage onNavigate={() => {}} pageId={initialPage} />
      ) : (() => {
        const PageComponent = pageComponents[initialPage];
        return <PageComponent />;
      })()}
    </main>
  );
}
