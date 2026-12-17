"use client";

import { AuthScreen } from "@/components/auth/auth-screen";
import { useAuth } from "@/components/auth/auth-provider";

export function AuthGate({ children }: { children: React.ReactNode }) {
  const { ready, token } = useAuth();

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
