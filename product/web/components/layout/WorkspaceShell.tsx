import type { ReactNode } from "react";

/**
 * Full-screen page shell shared by the standalone workspace routes
 * (`/invoice`, `/equipment`, …): provides a light-grey top section and a
 * rounded-top main section, with safe-area padding for Home Screen mode.
 */
export default function WorkspaceShell({
  topSection,
  actions,
  children,
}: {
  topSection?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
}) {
  return (
    <div className="flex min-h-dvh w-full flex-col bg-surface">
      <header
        className="flex w-full shrink-0 items-center justify-between gap-4 bg-surface px-4 pb-2 pt-3 sm:px-6"
        style={{
          // Safe-area insets are 0 in regular browsing and only kick in when
          // running standalone with viewport-fit=cover.
          paddingTop: "max(0.75rem, env(safe-area-inset-top))",
        }}
      >
        {topSection}
        <div className="flex shrink-0 items-center gap-2">{actions}</div>
      </header>
      <main className="w-full flex-1 rounded-t-3xl border-t border-slate-200 bg-surface px-4 pt-6 shadow-[0_-8px_24px_-24px_rgb(15_23_42/0.25)] sm:px-6">
        {children}
      </main>
    </div>
  );
}
