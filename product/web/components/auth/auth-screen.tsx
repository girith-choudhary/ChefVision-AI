"use client";

import { AuthShell } from "@/components/auth/auth-shell";
import { LoginForm } from "@/components/login-form";
import { FieldDescription } from "@/components/ui/field";

export function AuthScreen() {
  return (
    <AuthShell>
      <LoginForm />
      <FieldDescription className="px-6 text-center">
        By clicking continue, you agree to our <a href="#">Terms of Service</a> and{" "}
        <a href="#">Privacy Policy</a>.
      </FieldDescription>
    </AuthShell>
  );
}
