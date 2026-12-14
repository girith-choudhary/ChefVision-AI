"use client";

import { useCallback, useEffect, useState } from "react";
import ChatBarLayer from "../chat-layer/ChatBarLayer";
import MainAgentSurface from "../main/MainAgentSurface";
import {
  CameraSurface,
  useCameraSession,
  useSamLiveSegmentation,
} from "@/components/camera";
import type { PromptAttachment } from "../kokonutui/ai-prompt";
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
  menuOpen: boolean,
  onMenuToggle: () => void,
  titleOverride?: string,
) => (
  <WorkspacePicker
    instanceId="workspace-picker"
    onChange={(value) => onPageSelect((value === "all" ? "home" : value) as NavId)}
    menuOpen={menuOpen}
    onMenuToggle={onMenuToggle}
    titleOverride={titleOverride}
    options={workspaceOptions}
    variant="title"
    value={activePage === "home" ? "all" : activePage}
  />
);

type AppWorkspaceProps = {
  initialPage?: NavId;
};

function SessionMenuPanel({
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

export default function AppWorkspace({ initialPage = "home" }: AppWorkspaceProps) {
  const [selectedPage, setSelectedPage] = useState<NavId>(initialPage);
  const [displayedPage, setDisplayedPage] = useState<NavId>(initialPage);
  const [responseMode, setResponseMode] = useState(initialPage === "home");
  const [sessionMenuOpen, setSessionMenuOpen] = useState(false);
  const [cameraMode, setCameraMode] = useState(false);
  const [incomingAttachment, setIncomingAttachment] = useState<PromptAttachment | null>(null);
  const camera = useCameraSession();
  const liveSegmentation = useSamLiveSegmentation({
    videoRef: camera.videoRef,
    enabled: cameraMode && camera.stream !== null,
    prompt: "ingredient package",
    targetFps: 3,
  });

  function openSession(sessionId: string) {
    chatSession.selectSession(sessionId);
    setSelectedPage("home");
    setDisplayedPage("home");
    setResponseMode(true);
    window.history.replaceState(null, "", "/product");
  }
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

  function closeCamera() {
    camera.stop();
    setCameraMode(false);
  }

  async function captureCameraPhoto() {
    const file = await camera.capture();
    closeCamera();
    if (!file) return;

    const attachment: PromptAttachment = {
      destination: "context",
      file,
      id: `camera-${Date.now()}`,
      source: "camera",
    };
    showResponseSurface();
    setIncomingAttachment(attachment);
  }

  const consumeIncomingAttachment = useCallback(() => {
    setIncomingAttachment(null);
  }, []);

  return (
    <>
      <WorkspaceShell
        bare={false}
        topSection={workspacePicker(
          displayedPage,
          navigateToPage,
          sessionMenuOpen,
          () => setSessionMenuOpen((open) => !open),
          displayedPage === "home" ? chatSession.activeSession?.title : undefined
        )}
        menuPanel={
          sessionMenuOpen ? (
            <SessionMenuPanel
              onClose={() => setSessionMenuOpen(false)}
              onSelect={openSession}
              sessions={chatSession.sessions}
            />
          ) : null
        }
      >
        {cameraMode ? (
          <CameraSurface
            session={camera}
            scanning={!camera.starting}
            statusLabel="Looking for items"
            segmentation={liveSegmentation}
            targetFps={3}
          />
        ) : responseMode || displayedPage === "home" ? (
          <MainAgentSurface
            activeSession={chatSession.activeSession}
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
        cameraMode={cameraMode}
        cameraStarting={camera.starting}
        listening={chatSession.listening}
        onCameraCapture={() => void captureCameraPhoto()}
        onCameraClick={() => {
          setCameraMode(true);
          void camera.start("environment");
        }}
        onListeningStop={chatSession.stopVoiceSession}
        onCameraClose={closeCamera}
        incomingAttachment={incomingAttachment}
        onIncomingAttachmentConsumed={consumeIncomingAttachment}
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

