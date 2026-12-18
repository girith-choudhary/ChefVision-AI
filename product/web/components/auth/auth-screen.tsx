"use client";

import { GalleryVerticalEnd } from "lucide-react";

import { LoginForm } from "@/components/login-form";
import { FieldDescription } from "@/components/ui/field";

export function AuthScreen() {
  return (
    <div className="flex min-h-svh flex-col bg-background">
      <header className="flex items-center px-6 py-4 md:px-10">
        <div className="flex items-center gap-2 font-medium">
          <div className="flex size-6 items-center justify-center rounded-md bg-primary text-primary-foreground">
            <GalleryVerticalEnd className="size-4" />
          </div>
          ChefVision
        </div>
      </header>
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
