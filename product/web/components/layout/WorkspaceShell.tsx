import type { ReactNode, Ref } from "react";
import ThemeToggle from "./ThemeToggle";

/**
 * Full-screen page shell shared by the standalone workspace routes
 * (`/invoice`, `/equipment`, …): provides a light-grey top section and a
 * rounded-top main section, with safe-area padding for Home Screen mode.
 */
export default function WorkspaceShell({
  topSection,
  actions,
  children,
  menuPanel,
  mainRef,
  bare = false,
}: {
  topSection?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
  menuPanel?: ReactNode;
  mainRef?: Ref<HTMLElement>;
  bare?: boolean;
}) {
  return (
    <div className="flex h-dvh w-full flex-col overflow-hidden bg-surface">
      {bare ? null : (
        <>
          <header
            className="text-scale-110 relative flex w-full shrink-0 items-center bg-surface px-4 pb-4 pt-3 sm:px-6"
            style={{
              // Safe-area insets are 0 in regular browsing and only kick in when
              // running standalone with viewport-fit=cover.
              paddingTop: "max(0.75rem, env(safe-area-inset-top))",
            }}
          >
            <div className="relative w-full">{topSection}</div>
            <div className="absolute right-4 top-1/2 flex -translate-y-1/2 items-center gap-2 sm:right-6">
              <ThemeToggle />
              {actions}
            </div>
          </header>
          {menuPanel ? <div className="px-4 pb-3 sm:px-6">{menuPanel}</div> : null}
        </>
      )}
      <main
        ref={mainRef}
        className={`app-scrollbar min-h-0 w-full flex-1 ${
          bare
            ? "overflow-hidden bg-black"
            : "overflow-y-auto overscroll-contain rounded-t-[32px] border-t border-slate-200 bg-surface px-4 pt-2 sm:px-6 dark:border-white/25"
        }`}
      >
        {children}
      </main>
    </div>
  );
}
