import type { ReactNode, Ref } from "react";
import { AnimatePresence, motion } from "motion/react";
import { MENU_PANEL_TRANSITION } from "./animations";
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
  sidebar,
  overlay,
  mainRef,
  bare = false,
}: {
  topSection?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
  menuPanel?: ReactNode;
  sidebar?: ReactNode;
  overlay?: ReactNode;
  mainRef?: Ref<HTMLElement>;
  bare?: boolean;
}) {
  return (
    <div className="flex h-dvh w-full overflow-hidden bg-app-bg">
      {sidebar}
      <div className="relative flex min-w-0 flex-1 flex-col">
        {bare ? null : (
          <>
            <header
              className="text-scale-110 relative flex w-full shrink-0 items-center bg-app-bg px-4 pb-4 pt-3 sm:px-6 md:min-h-[4.25rem] md:px-8 md:pb-3 lg:min-h-[4.5rem] lg:px-10"
              style={{
                // Safe-area insets are 0 in regular browsing and only kick in when
                // running standalone with viewport-fit=cover.
                paddingTop: "max(0.75rem, env(safe-area-inset-top))",
              }}
            >
              <div className="relative w-full">{topSection}</div>
              <div className="absolute right-4 top-1/2 flex -translate-y-1/2 items-center gap-2 sm:right-6 md:right-8 lg:right-10">
                <ThemeToggle />
                {actions}
              </div>
            </header>
            <AnimatePresence initial={false}>
              {menuPanel ? (
                <motion.div
                  animate={{ height: "auto", opacity: 1 }}
                  className="overflow-hidden px-4 sm:px-6"
                  exit={{ height: 0, opacity: 0 }}
                  initial={{ height: 0, opacity: 0 }}
                  key="menu-panel"
                  transition={MENU_PANEL_TRANSITION}
                >
                  <div className="pb-3">{menuPanel}</div>
                </motion.div>
              ) : null}
            </AnimatePresence>
          </>
        )}
        <main
          ref={mainRef}
          className={`app-scrollbar min-h-0 w-full flex-1 ${
            bare
              ? "overflow-hidden bg-black"
              : "overflow-y-auto overscroll-contain rounded-t-[32px] border-t border-app-border bg-app-surface px-4 pt-2 pb-32 sm:px-6"
          }`}
        >
          {children}
        </main>
        {overlay}
      </div>
    </div>
  );
}
