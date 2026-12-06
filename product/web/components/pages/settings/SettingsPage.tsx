"use client";

import { Settings as SettingsIcon } from "lucide-react";
import { PageHeader } from "../../shared/ui";

export default function SettingsPage() {
  return (
    <div className="space-y-5">
      <PageHeader title="Settings" />
      <div className="rounded-2xl bg-slate-50 p-8 text-center">
        <SettingsIcon className="mx-auto h-6 w-6 text-slate-300" />
        <p className="mt-2 text-xs text-slate-400">
          General settings, integrations, and preferences will live here.
        </p>
      </div>
    </div>
  );
}
