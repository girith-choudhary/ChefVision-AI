"use client";

import Link from "next/link";

import { testUiGroups } from "@/components/test/ui-catalog";

export default function TestPage() {
  return (
    <div className="mx-auto w-full max-w-3xl space-y-8 py-4">
      <header className="space-y-1">
        <h1 className="font-display text-2xl font-semibold tracking-tight">
          UI inspector
        </h1>
        <p className="text-sm text-app-muted">Pick a screen to inspect it.</p>
      </header>
      {testUiGroups.map((group) => (
        <section className="space-y-3" key={group.label}>
          <h2 className="text-xs font-semibold uppercase tracking-[0.18em] text-app-muted">
            {group.label}
          </h2>
          <div className="grid sm:grid-cols-2">
            {group.items.map((item) => (
              <Link
                className="block border border-app-border bg-app-panel p-4 transition-colors hover:bg-app-hover"
                href={`/test/${item.slug}`}
                key={item.slug}
              >
                <p className="font-medium text-app-fg">{item.label}</p>
                <p className="mt-0.5 text-sm text-app-muted">{item.description}</p>
              </Link>
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}
