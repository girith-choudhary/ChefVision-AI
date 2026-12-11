"use client";

import { useEffect, useState } from "react";
import ChatBarLayer from "../chat-layer/ChatBarLayer";
import MainAgentSurface from "../main/MainAgentSurface";
import { useChatSession } from "../home/use-chat-session";
import ObservabilityPage from "../data/ObservabilityPage";
import { pageComponents, type NavId } from "./workspace.data";
import { routeSegmentsByNavId } from "./workspace-routes";
import WorkspaceShell from "./WorkspaceShell";
import { WorkspacePicker } from "../shared/workspace-picker";
import { workspaceOptions } from "./workspace.data";

const workspacePicker = (
  activePage: NavId,
  onPageSelect: (page: NavId) => void,
) => (
  <WorkspacePicker
    instanceId="workspace-picker"
    onChange={(value) => onPageSelect((value === "all" ? "home" : value) as NavId)}
    options={workspaceOptions}
    variant="title"
    value={activePage === "home" ? "all" : activePage}
  />
);

type AppWorkspaceProps = {
  initialPage?: NavId;
};

export default function AppWorkspace({ initialPage = "home" }: AppWorkspaceProps) {
  const [selectedPage, setSelectedPage] = useState<NavId>(initialPage);
  const [displayedPage, setDisplayedPage] = useState<NavId>(initialPage);
  const [responseMode, setResponseMode] = useState(initialPage === "home");
  const chatSession = useChatSession(selectedPage);

  useEffect(() => {
    window.scrollTo({ top: 0 });
  }, [displayedPage]);

  function navigateToPage(page: NavId) {
    setSelectedPage(page);
    setDisplayedPage(page);
    setResponseMode(false);
    window.history.replaceState(
      null,
      "",
      page === "home" ? "/product" : `/product/${routeSegmentsByNavId[page]}`
    );
  }

  function showResponseSurface() {
    setResponseMode(true);
  }

  return (
    <>
      <WorkspaceShell
        topSection={workspacePicker(displayedPage, navigateToPage)}
      >
        {responseMode || displayedPage === "home" ? (
          <MainAgentSurface
            activeSession={chatSession.activeSession}
            activeSessionId={chatSession.activeSessionId}
            onSessionSelect={chatSession.selectSession}
            sessions={chatSession.sessions}
            thinking={chatSession.thinking}
            pendingPrompt={chatSession.pendingPrompt}
            pendingText={chatSession.pendingText}
            pendingCalls={chatSession.pendingCalls}
            pendingSteps={chatSession.pendingSteps}
            pendingVisual={chatSession.pendingVisual}
            onAction={(value) => void chatSession.submit(value)}
          />
        ) : displayedPage === "data.traces" || displayedPage === "data.uptime" ? (
          <ObservabilityPage onNavigate={navigateToPage} pageId={displayedPage} />
        ) : (() => {
          const PageComponent = pageComponents[displayedPage];
          return <PageComponent />;
        })()}
      </WorkspaceShell>
      <ChatBarLayer
        listening={chatSession.listening}
        onListeningStop={chatSession.stopVoiceSession}
        onMicClick={() => {
          if (chatSession.listening) {
            chatSession.stopVoiceSession();
            return;
          }
          void chatSession.startVoiceSession();
        }}
        onSubmit={(value, attachments) => {
          showResponseSurface();
          void chatSession.submit(value, attachments);
        }}
      />
    </>
  );
}

