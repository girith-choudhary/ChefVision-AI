"use client";

import { usePathname } from "next/navigation";
import { AuthScreen } from "@/components/auth/auth-screen";
import { useAuth } from "@/components/auth/auth-provider";

export function AuthGate({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { ready, token } = useAuth();

  if (pathname === "/") return <>{children}</>;

  if (!ready) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-white text-slate-500 dark:bg-black dark:text-zinc-400">
        Loading…
      </div>
    );
  }

  if (!token) return <AuthScreen />;

  return <>{children}</>;
}
