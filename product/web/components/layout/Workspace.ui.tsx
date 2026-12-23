"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/components/auth/auth-provider";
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
import SessionMenuPanel, { PENDING_SESSION_KEY } from "./SessionMenuPanel";
import { WorkspaceHeader } from "./WorkspaceHeader";
import WorkspaceShell from "./WorkspaceShell";
import { WorkspaceSidebar } from "./WorkspaceSidebar";
import {
  UI_INSPECTOR_VALUE,
  workspaceOptions,
  workspaceOptionsFor,
} from "./workspace.data";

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

export default function AppWorkspace({ initialPage = "home" }: AppWorkspaceProps) {
  const { user } = useAuth();
  const router = useRouter();
  const isAdmin = Boolean(user?.is_admin);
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
    const pending = window.sessionStorage.getItem(PENDING_SESSION_KEY);
    if (!pending || !chatSession.sessions.some((session) => session.id === pending)) return;
    window.sessionStorage.removeItem(PENDING_SESSION_KEY);
    chatSession.selectSession(pending);
    setSelectedPage("home");
    setDisplayedPage("home");
    setResponseMode(true);
    window.history.replaceState(null, "", "/product");
  }, [chatSession.sessions]);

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

  function selectWorkspaceOption(value: string) {
    if (value === UI_INSPECTOR_VALUE) {
      router.push("/test");
      return;
    }
    navigateToPage((value === "all" ? "home" : value) as NavId);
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
          onChange={selectWorkspaceOption}
          onToggle={toggleSidebar}
          options={workspaceOptionsFor(isAdmin)}
          value={displayedPage === "home" ? "all" : displayedPage}
        />
      }
      topSection={
        <WorkspaceHeader
          menuOpen={sessionMenuOpen}
          onMenuToggle={() => setSessionMenuOpen((open) => !open)}
          onSelect={selectWorkspaceOption}
          options={workspaceOptionsFor(isAdmin)}
          pickerInstanceId="workspace-picker"
          title={headerTitle}
          titleOverride={
            displayedPage === "home"
              ? chatSession.activeSession?.title
              : undefined
          }
          value={displayedPage === "home" ? "all" : displayedPage}
        />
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
      ) : displayedPage === "data.traces" && !isAdmin ? (
        <div className="flex min-h-[50vh] items-center justify-center px-6 text-app-fg">
          <div className="space-y-2 text-center">
            <h1 className="font-display text-2xl font-semibold">Page not found</h1>
            <p className="text-sm text-app-muted">
              The page you requested does not exist.
            </p>
          </div>
        </div>
      ) : displayedPage === "data.traces" || displayedPage === "data.uptime" ? (
        <ObservabilityPage onNavigate={navigateToPage} pageId={displayedPage} />
      ) : (() => {
        const PageComponent = pageComponents[displayedPage];
        return <PageComponent />;
      })()}
    </WorkspaceShell>
  );
}

