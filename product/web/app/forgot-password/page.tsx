"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";

import { AuthShell } from "@/components/auth/auth-shell";
import { Button } from "@/components/ui/button";
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { apiRequest } from "@/lib/api";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [sent, setSent] = useState(false);

  const onSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const response = await apiRequest("/auth/forgot-password", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: email.trim() }),
      });
      if (!response.ok) {
        let message = `Request failed (${response.status})`;
        try {
          const payload = (await response.json()) as { detail?: unknown };
          if (typeof payload.detail === "string") message = payload.detail;
        } catch {}
        throw new Error(message);
      }
      setSent(true);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Something went wrong");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthShell>
      <form
        className="flex flex-col gap-6 rounded-xl bg-app-hover p-6 text-app-fg"
        onSubmit={(event) => void onSubmit(event)}
      >
        <div className="flex flex-col gap-2">
          <h1 className="font-display text-2xl font-semibold">Forgot password?</h1>
          <p className="text-sm text-app-muted">
            {sent
              ? "If an account exists for that email, we've sent a 10-character reset code. It expires in 10 minutes."
              : "Enter your email and we'll send you a 10-character reset code. It expires in 10 minutes."}
          </p>
        </div>
        {sent ? (
          <FieldGroup className="gap-3">
            <Link
              className="text-center text-sm text-app-muted transition-colors hover:text-app-fg"
              href="/product"
            >
              Back to log in
            </Link>
          </FieldGroup>
        ) : (
          <FieldGroup>
            <Field>
              <FieldLabel htmlFor="forgot-email">Email</FieldLabel>
              <Input
                autoComplete="email"
                id="forgot-email"
                maxLength={254}
                onChange={(event) => setEmail(event.target.value)}
                placeholder="chef@restaurant.com"
                required
                type="email"
                value={email}
              />
            </Field>
            {error && (
              <p className="rounded-md bg-destructive/10 px-3 py-2 text-destructive">
                {error}
              </p>
            )}
            <Field>
              <Button disabled={submitting} type="submit">
                {submitting ? "Please wait…" : "Send reset code"}
              </Button>
            </Field>
          </FieldGroup>
        )}
      </form>
      {!sent && (
        <Link
          className="text-center text-sm text-app-muted transition-colors hover:text-app-fg"
          href="/product"
        >
          Back to log in
        </Link>
      )}
    </AuthShell>
  );
}
