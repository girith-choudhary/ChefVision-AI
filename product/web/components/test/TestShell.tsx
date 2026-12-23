"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { useAuth } from "@/components/auth/auth-provider";
import { useChatSession } from "@/components/home/use-chat-session";
import SessionMenuPanel, {
  PENDING_SESSION_KEY,
} from "@/components/layout/SessionMenuPanel";
import { WorkspaceHeader } from "@/components/layout/WorkspaceHeader";
import WorkspaceShell from "@/components/layout/WorkspaceShell";
import { WorkspaceSidebar } from "@/components/layout/WorkspaceSidebar";
import { routeSegmentsByNavId } from "@/components/layout/workspace-routes";
import {
  UI_INSPECTOR_VALUE,
  workspaceOptionsFor,
  type NavId,
} from "@/components/layout/workspace.data";

export default function TestShell({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const { user } = useAuth();
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [sessionMenuOpen, setSessionMenuOpen] = useState(false);
  const options = workspaceOptionsFor(Boolean(user?.is_admin));
  const chatSession = useChatSession("home");

  function navigate(value: string) {
    if (value === UI_INSPECTOR_VALUE) {
      router.push("/test");
      return;
    }
    const navId = (value === "all" ? "home" : value) as NavId;
    const segment = routeSegmentsByNavId[navId];
    router.push(segment ? `/product/${segment}` : "/product");
  }

  function openSession(sessionId: string) {
    try {
      window.sessionStorage.setItem(PENDING_SESSION_KEY, sessionId);
    } catch {}
    setSessionMenuOpen(false);
    router.push("/product");
  }

  return (
    <WorkspaceShell
      sidebar={
        <WorkspaceSidebar
          collapsed={sidebarCollapsed}
          onChange={navigate}
          onToggle={() => setSidebarCollapsed((current) => !current)}
          options={options}
          value={UI_INSPECTOR_VALUE}
        />
      }
      topSection={
        <WorkspaceHeader
          menuOpen={sessionMenuOpen}
          onMenuToggle={() => setSessionMenuOpen((open) => !open)}
          onSelect={navigate}
          options={options}
          pickerInstanceId="workspace-picker"
          title="UI inspector"
          value={UI_INSPECTOR_VALUE}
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
      {children}
    </WorkspaceShell>
  );
}
