"use client";

import BrandLink from "@/components/layout/BrandLink";
import ThemeToggle from "@/components/layout/ThemeToggle";
import { LoginForm } from "@/components/login-form";
import { FieldDescription } from "@/components/ui/field";

export function AuthScreen() {
  return (
    <div className="flex min-h-svh flex-col bg-background">
      <div className="fixed top-5 left-5 z-20">
        <BrandLink />
      </div>
      <div className="fixed top-5 right-5 z-20">
        <ThemeToggle />
      </div>
      <main className="flex flex-1 flex-col items-center justify-center gap-6 px-6 pb-10 md:px-10">
        <div className="flex w-full max-w-sm flex-col gap-6">
          <LoginForm />
          <FieldDescription className="px-6 text-center">
            By clicking continue, you agree to our <a href="#">Terms of Service</a> and{" "}
            <a href="#">Privacy Policy</a>.
          </FieldDescription>
        </div>
      </main>
    </div>
  );
}
