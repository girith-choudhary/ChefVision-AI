"use client";

import { useState } from "react";
import { LogOut } from "lucide-react";

import {
  Card,
  CardContent,
} from "@/components/ui/card";
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { useAuth } from "@/components/auth/auth-provider";

const readOnlyInput =
  "border-0 bg-app-hover shadow-none focus-visible:border-0 focus-visible:ring-0 dark:bg-app-hover";

export default function SettingsPage() {
  const { user, logout } = useAuth();
  const [loggingOut, setLoggingOut] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleLogout() {
    if (loggingOut || !window.confirm("Log out of ChefVision?")) return;
    setLoggingOut(true);
    setError(null);
    try {
      await logout();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Log out failed");
      setLoggingOut(false);
    }
  }

  return (
    <div className="mx-auto w-full max-w-2xl space-y-3">
      <Card className="border-0 shadow-none">
        <CardContent>
          <FieldGroup>
            <Field>
              <FieldLabel htmlFor="restaurant-name">Restaurant name</FieldLabel>
              <Input
                className={readOnlyInput}
                id="restaurant-name"
                readOnly
                value={user?.restaurant_name ?? ""}
              />
            </Field>
            <Field>
              <FieldLabel htmlFor="user-name">User name</FieldLabel>
              <Input
                className={readOnlyInput}
                id="user-name"
                readOnly
                value={user?.display_name || user?.username || ""}
              />
            </Field>
          </FieldGroup>
        </CardContent>
      </Card>
      <button
        className="flex w-full items-center justify-between rounded-lg bg-app-hover px-4 py-3 text-sm font-medium transition-colors hover:bg-app-active disabled:opacity-50"
        disabled={loggingOut}
        onClick={handleLogout}
        type="button"
      >
        <span>{loggingOut ? "Logging out…" : "Log out"}</span>
        <LogOut aria-hidden className="size-4" />
      </button>
      {error ? <p className="px-4 text-sm text-destructive">{error}</p> : null}
    </div>
  );
}
