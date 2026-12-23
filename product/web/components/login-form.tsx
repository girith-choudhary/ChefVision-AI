"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";

import { useAuth } from "@/components/auth/auth-provider";
import SmoothTab from "@/components/kokonutui/smooth-tab";
import { Button } from "@/components/ui/button";
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";

type Mode = "login" | "signup";

export function LoginForm({ className, ...props }: React.ComponentProps<"form">) {
  const { login, signup } = useAuth();
  const [mode, setMode] = useState<Mode>("login");
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const onSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    if (mode === "signup" && password !== confirmPassword) {
      setError("Passwords do not match");
      return;
    }
    setSubmitting(true);
    try {
      if (mode === "login") {
        await login(identifier.trim(), password);
      } else {
        await signup(identifier.trim(), password);
      }
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Something went wrong");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form
      className={cn(
        "flex flex-col gap-6 rounded-xl bg-app-hover p-6 text-app-fg",
        className,
      )}
      onSubmit={(event) => void onSubmit(event)}
      {...props}
    >
      <SmoothTab
        items={[
          { id: "login", title: "Log in" },
          { id: "signup", title: "Sign up" },
        ]}
        label="Authentication"
        onChange={(tabId) => {
          setMode(tabId as Mode);
          setError(null);
        }}
        value={mode}
      />
      <FieldGroup>
        <Field>
          <FieldLabel htmlFor="auth-email">Email</FieldLabel>
          <Input
            autoComplete="email"
            id="auth-email"
            maxLength={254}
            onChange={(event) => setIdentifier(event.target.value)}
            placeholder="chef@restaurant.com"
            required
            type="email"
            value={identifier}
          />
        </Field>
        <Field>
          <FieldLabel htmlFor="auth-password">Password</FieldLabel>
          <Input
            autoComplete={mode === "login" ? "current-password" : "new-password"}
            id="auth-password"
            maxLength={128}
            minLength={mode === "signup" ? 8 : undefined}
            onChange={(event) => setPassword(event.target.value)}
            placeholder="••••••••"
            required
            type="password"
            value={password}
          />
          {mode === "login" && (
            <Link
              className="text-right text-[0.85rem] text-app-muted transition-colors hover:text-app-fg"
              href="/forgot-password"
            >
              Forgot password?
            </Link>
          )}
        </Field>
        {mode === "signup" && (
          <Field>
            <FieldLabel htmlFor="auth-password-confirm">Reconfirm password</FieldLabel>
            <Input
              autoComplete="new-password"
              id="auth-password-confirm"
              maxLength={128}
              minLength={8}
              onChange={(event) => setConfirmPassword(event.target.value)}
              placeholder="••••••••"
              required
              type="password"
              value={confirmPassword}
            />
          </Field>
        )}
        {error && (
          <p className="rounded-md bg-destructive/10 px-3 py-2 text-destructive">{error}</p>
        )}
        <Field>
          <Button disabled={submitting} type="submit">
            {submitting ? "Please wait…" : mode === "login" ? "Log in" : "Let's begin"}
          </Button>
        </Field>
      </FieldGroup>
    </form>
  );
}
