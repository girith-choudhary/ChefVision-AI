"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Menu } from "lucide-react";
import ChatBarLayer from "../chat-layer/ChatBarLayer";
import MainAgentSurface from "../main/MainAgentSurface";
import PendingTodosBanner from "../checklists/PendingTodosBanner";
import {
  CameraSurface,
  useCameraSession,
} from "@/components/camera";
import type { PromptAttachment } from "../kokonutui/ai-prompt";
import { useChatSession } from "../home/use-chat-session";
import ObservabilityPage from "../data/ObservabilityPage";
import { navGroups, pageComponents, type NavId } from "./workspace.data";
import { routeSegmentsByNavId } from "./workspace-routes";
import WorkspaceShell from "./WorkspaceShell";
import { WorkspaceSidebar } from "./WorkspaceSidebar";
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

function pageLabel(page: NavId): string {
  if (page === "home") return "Home";

  const option = workspaceOptions.find((entry) => entry.value === page);
  if (option) return option.label;

  for (const group of navGroups) {
    const item = group.items.find((entry) => entry.id === page);
    if (item) return item.label;
  }

  return "Home";
}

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
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [cameraMode, setCameraMode] = useState(false);
  const [incomingAttachment, setIncomingAttachment] = useState<PromptAttachment | null>(null);
  const mainRef = useRef<HTMLElement | null>(null);
  const camera = useCameraSession();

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

  useEffect(() => {
    setSidebarCollapsed(
      window.localStorage.getItem("workspace-sidebar-collapsed") === "1"
    );
  }, []);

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

  function toggleSidebar() {
    setSidebarCollapsed((collapsed) => {
      const next = !collapsed;
      window.localStorage.setItem(
        "workspace-sidebar-collapsed",
        next ? "1" : "0"
      );
      return next;
    });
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

  const headerTitle =
    displayedPage === "home"
      ? chatSession.activeSession?.title ?? "Home"
      : pageLabel(displayedPage);

  return (
    <WorkspaceShell
      bare={false}
      mainRef={mainRef}
      overlay={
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
      }
      sidebar={
        <WorkspaceSidebar
          collapsed={sidebarCollapsed}
          onChange={(value) =>
            navigateToPage((value === "all" ? "home" : value) as NavId)
          }
          onToggle={toggleSidebar}
          options={workspaceOptions}
          value={displayedPage === "home" ? "all" : displayedPage}
        />
      }
      topSection={
        <>
          <div className="md:hidden">
            {workspacePicker(
              displayedPage,
              navigateToPage,
              sessionMenuOpen,
              () => setSessionMenuOpen((open) => !open),
              displayedPage === "home"
                ? chatSession.activeSession?.title
                : undefined
            )}
          </div>
            <div className="hidden min-h-9 w-full items-center gap-2 md:flex">
              <button
                aria-expanded={sessionMenuOpen}
                aria-label="Toggle session menu"
                className="flex size-8 shrink-0 items-center justify-center rounded-full text-app-subtle transition-colors hover:bg-app-hover hover:text-app-fg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-app-ring"
                onClick={() => setSessionMenuOpen((open) => !open)}
                type="button"
              >
                <Menu className="size-5" />
              </button>
              <span className="text-scale-125 min-w-0 flex-1 truncate text-center font-display tracking-tight text-app-fg">
                {headerTitle}
              </span>
              <span aria-hidden="true" className="size-8 shrink-0" />
            </div>
        </>
      }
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
      {cameraMode ? null : <PendingTodosBanner />}
      {cameraMode ? (
        <CameraSurface
          session={camera}
          scanning={!camera.starting}
          statusLabel="Looking for items"
        />
      ) : responseMode || displayedPage === "home" ? (
        <MainAgentSurface
          activeSession={chatSession.activeSession}
          scrollRef={mainRef}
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
  );
}

