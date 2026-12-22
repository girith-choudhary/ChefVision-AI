"use client";

import { usePathname } from "next/navigation";
import { AuthScreen } from "@/components/auth/auth-screen";
import { useAuth } from "@/components/auth/auth-provider";
import { OnboardingFlow } from "@/components/onboarding/OnboardingFlow";

export function AuthGate({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { ready, token, user } = useAuth();

  if (pathname === "/") return <>{children}</>;

  if (!ready) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background text-muted-foreground">
        Loading…
      </div>
    );
  }

  if (!token) return <AuthScreen />;

  if (user?.onboarding_completed === false) return <OnboardingFlow />;

  return <>{children}</>;
}
