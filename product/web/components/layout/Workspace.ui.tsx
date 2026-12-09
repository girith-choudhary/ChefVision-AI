"use client";

import { useEffect, useState } from "react";
import ChatPane from "../home/ChatPane";
import { useChatSession } from "../home/use-chat-session";
import ObservabilityPage from "../data/ObservabilityPage";
import { pageComponents, type NavId } from "./workspace.data";
import { routeSegmentsByNavId } from "./workspace-routes";
import FloatingChatBar from "./FloatingChatBar.ui";

type AppWorkspaceProps = {
  initialPage?: NavId;
};

export default function AppWorkspace({ initialPage = "home" }: AppWorkspaceProps) {
  const [selectedPage, setSelectedPage] = useState<NavId>(initialPage);
  const [displayedPage, setDisplayedPage] = useState<NavId>(initialPage);
  const chatSession = useChatSession(selectedPage);
  const isHome = displayedPage === "home";

  useEffect(() => {
    window.scrollTo({ top: 0 });
  }, [displayedPage]);

  function navigateToPage(page: NavId) {
    setSelectedPage(page);
    setDisplayedPage(page);
    window.history.replaceState(
      null,
      "",
      page === "home" ? "/product" : `/product/${routeSegmentsByNavId[page]}`
    );
  }

  function showChatUi() {
    setDisplayedPage("home");
  }

  return (
    <>
      <main className={`min-h-screen w-full ${isHome ? "bg-chrome" : "bg-surface"}`}>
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
      ) : displayedPage === "data.traces" || displayedPage === "data.uptime" ? (
        <ObservabilityPage onNavigate={navigateToPage} pageId={displayedPage} />
        ) : (() => {
        const PageComponent = pageComponents[displayedPage];
          return <PageComponent />;
        })()}
      </main>
      <FloatingChatBar
        activePage={selectedPage === "home" ? "all" : selectedPage}
        onPageSelect={(value) => navigateToPage((value === "all" ? "home" : value) as NavId)}
        listening={chatSession.listening}
        onListeningStop={chatSession.stopVoiceSession}
        onMicClick={() => {
          if (chatSession.listening) {
            chatSession.stopVoiceSession();
            return;
          }
          void chatSession.startVoiceSession();
        }}
        onSubmit={(value) => {
          showChatUi();
          void chatSession.submit(value);
        }}
      />
    </>
  );
}
