"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState, type FormEvent } from "react";

import { AuthShell } from "@/components/auth/auth-shell";
import type { AuthUser } from "@/components/auth/auth-provider";
import { Button } from "@/components/ui/button";
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { apiRequest } from "@/lib/api";
import { writeToken, writeUser } from "@/lib/auth";

type VerifyState = "checking" | "valid" | "invalid";

function ResetPasswordForm() {
  const searchParams = useSearchParams();
  const linkCode = (searchParams.get("code") ?? "").trim().toUpperCase();
  const [verifyState, setVerifyState] = useState<VerifyState>("checking");
  const [code, setCode] = useState(linkCode);
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    let active = true;
    if (!/^[A-Z0-9]{10}$/.test(linkCode)) {
      setVerifyState("invalid");
      return;
    }
    void (async () => {
      try {
        const response = await apiRequest("/auth/reset-password/verify", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ code: linkCode }),
        });
        if (active) setVerifyState(response.ok ? "valid" : "invalid");
      } catch {
        if (active) setVerifyState("invalid");
      }
    })();
    return () => {
      active = false;
    };
  }, [linkCode]);

  const onSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    if (password !== confirmPassword) {
      setError("Passwords do not match");
      return;
    }
    setSubmitting(true);
    try {
      const response = await apiRequest("/auth/reset-password", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          code: code.trim().toUpperCase(),
          password,
          confirm_password: confirmPassword,
        }),
      });
      if (!response.ok) {
        let message = `Request failed (${response.status})`;
        try {
          const payload = (await response.json()) as { detail?: unknown };
          if (typeof payload.detail === "string") message = payload.detail;
        } catch {}
        throw new Error(message);
      }
      const payload = (await response.json()) as {
        access_token: string;
        user: AuthUser;
      };
      writeToken(payload.access_token);
      writeUser(payload.user);
      window.location.assign("/product");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Something went wrong");
      setSubmitting(false);
    }
  };

  if (verifyState === "checking") {
    return (
      <div className="flex flex-col gap-6 rounded-xl bg-app-hover p-6 text-app-fg">
        <div className="flex flex-col gap-2">
          <h1 className="font-display text-2xl font-semibold">Reset password</h1>
          <p className="text-sm text-app-muted">Verifying your reset link…</p>
        </div>
      </div>
    );
  }

  if (verifyState === "invalid") {
    return (
      <div className="flex flex-col gap-6 rounded-xl bg-app-hover p-6 text-app-fg">
        <div className="flex flex-col gap-2">
          <h1 className="font-display text-2xl font-semibold">Reset link invalid</h1>
          <p className="text-sm text-app-muted">
            This reset link is invalid or has expired. Request a new code to continue.
          </p>
        </div>
        <Button asChild>
          <Link href="/forgot-password">Request a new code</Link>
        </Button>
        <Link
          className="text-center text-sm text-app-muted transition-colors hover:text-app-fg"
          href="/product"
        >
          Back to log in
        </Link>
      </div>
    );
  }

  return (
    <form
      className="flex flex-col gap-6 rounded-xl bg-app-hover p-6 text-app-fg"
      onSubmit={(event) => void onSubmit(event)}
    >
      <div className="flex flex-col gap-2">
        <h1 className="font-display text-2xl font-semibold">Reset password</h1>
        <p className="text-sm text-app-muted">
          Enter the 10-character code from your email and choose a new password.
        </p>
      </div>
      <FieldGroup>
        <Field>
          <FieldLabel htmlFor="reset-code">Code</FieldLabel>
          <Input
            autoCapitalize="characters"
            autoComplete="one-time-code"
            className="font-mono tracking-[0.2em] uppercase"
            id="reset-code"
            maxLength={10}
            minLength={10}
            onChange={(event) => setCode(event.target.value.toUpperCase())}
            pattern="[A-Za-z0-9]{10}"
            placeholder="ABCDEFGHIJ"
            required
            spellCheck={false}
            value={code}
          />
        </Field>
        <Field>
          <FieldLabel htmlFor="reset-password">New password</FieldLabel>
          <Input
            autoComplete="new-password"
            id="reset-password"
            maxLength={128}
            minLength={8}
            onChange={(event) => setPassword(event.target.value)}
            placeholder="••••••••"
            required
            type="password"
            value={password}
          />
        </Field>
        <Field>
          <FieldLabel htmlFor="reset-password-confirm">Reconfirm password</FieldLabel>
          <Input
            autoComplete="new-password"
            id="reset-password-confirm"
            maxLength={128}
            minLength={8}
            onChange={(event) => setConfirmPassword(event.target.value)}
            placeholder="••••••••"
            required
            type="password"
            value={confirmPassword}
          />
        </Field>
        {error && (
          <p className="rounded-md bg-destructive/10 px-3 py-2 text-destructive">
            {error}
          </p>
        )}
        <Field>
          <Button disabled={submitting} type="submit">
            {submitting ? "Please wait…" : "Reset password"}
          </Button>
        </Field>
      </FieldGroup>
      <div className="flex flex-col gap-2">
        <Link
          className="text-center text-sm text-app-muted transition-colors hover:text-app-fg"
          href="/forgot-password"
        >
          Request a new code
        </Link>
        <Link
          className="text-center text-sm text-app-muted transition-colors hover:text-app-fg"
          href="/product"
        >
          Back to log in
        </Link>
      </div>
    </form>
  );
}

export default function ResetPasswordPage() {
  return (
    <AuthShell>
      <Suspense fallback={null}>
        <ResetPasswordForm />
      </Suspense>
    </AuthShell>
  );
}
