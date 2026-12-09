import type { ReactNode } from "react";

/**
 * Full-screen page shell shared by the standalone workspace routes
 * (`/invoice`, `/equipment`, …): fills the viewport edge to edge, with
 * safe-area padding for standalone (Home Screen) mode.
 */
export default function WorkspaceShell({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-dvh w-full flex-col bg-surface">
      <main
        className="w-full flex-1 bg-surface px-4 sm:px-6"
        style={{
          // Safe-area insets are 0 in regular browsing and only kick in when
          // running standalone with viewport-fit=cover.
          paddingTop: "max(1.5rem, env(safe-area-inset-top))",
        }}
      >
        {children}
      </main>
    </div>
  );
}
