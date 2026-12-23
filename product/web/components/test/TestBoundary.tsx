"use client";

import Link from "next/link";
import type { ReactNode } from "react";

import { useAuth } from "@/components/auth/auth-provider";

export default function TestBoundary({ children }: { children: ReactNode }) {
  const { user } = useAuth();

  if (!user?.is_admin) {
    return (
      <div className="flex min-h-dvh items-center justify-center bg-app-bg px-6 text-app-fg">
        <div className="space-y-2 text-center">
          <h1 className="font-display text-2xl font-semibold">Page not found</h1>
          <p className="text-sm text-app-muted">
            The page you requested does not exist.
          </p>
          <Link
            className="inline-block text-sm text-app-accent transition-colors hover:text-app-accent-strong"
            href="/product"
          >
            Back to workspace
          </Link>
        </div>
      </div>
    );
  }

  return <>{children}</>;
}
