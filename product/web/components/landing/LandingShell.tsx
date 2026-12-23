import Link from "next/link";
import { ArrowUpRight } from "lucide-react";
import LandingThemeToggle from "./LandingThemeToggle";

const LANDING_CSS = `
.landing-shell {
  color-scheme: light;
  --l-bg: #ffffff;
  --l-surface: #f8fafc;
  --l-fg: #111827;
  --l-muted: #4b5563;
  --l-subtle: #6b7280;
  --l-faint: #9ca3af;
  --l-border: #e5e7eb;
  --l-accent: #3b78e7;
  --l-accent-strong: #2b64d0;
  --l-on-accent: #ffffff;
  --l-glass: #ffffff;
  --l-glass-fg: #111827;
  --l-glass-muted: #6b7280;
}
.dark .landing-shell {
  color-scheme: dark;
  --l-bg: #0a0a0a;
  --l-surface: #111113;
  --l-fg: #f9fafb;
  --l-muted: #a1a1aa;
  --l-subtle: #9ca3af;
  --l-faint: #71717a;
  --l-border: #27272a;
  --l-accent: #3b78e7;
  --l-accent-strong: #2b64d0;
  --l-on-accent: #ffffff;
  --l-glass: #ffffff;
  --l-glass-fg: #111827;
  --l-glass-muted: #6b7280;
}
@keyframes landing-progress {
  from {
    width: 0%;
  }
  to {
    width: 100%;
  }
}
@keyframes landing-fade {
  from {
    opacity: 0;
  }
  to {
    opacity: 1;
  }
}
`;

const NAV_ITEMS = [
  { label: "Features", href: "/#features" },
  { label: "Blog", href: "/blog" },
];

export function GridNodes() {
  return (
    <>
      <span
        aria-hidden="true"
        className="pointer-events-none absolute -left-[3px] -top-[3px] z-10 size-[5px] border border-[color:var(--l-border)] bg-[color:var(--l-bg)]"
      />
      <span
        aria-hidden="true"
        className="pointer-events-none absolute -right-[3px] -top-[3px] z-10 size-[5px] border border-[color:var(--l-border)] bg-[color:var(--l-bg)]"
      />
    </>
  );
}

export default function LandingShell({ children }: { children: React.ReactNode }) {
  return (
    <div className="landing-shell min-h-screen scroll-smooth bg-[color:var(--l-surface)] text-[color:var(--l-fg)] antialiased">
      <style>{LANDING_CSS}</style>
      <div className="mx-auto flex min-h-screen w-full max-w-[1200px] flex-col border-x border-[color:var(--l-border)] bg-[color:var(--l-bg)]">
        {/* Announcement bar */}
        <div className="relative overflow-hidden border-b border-[color:var(--l-border)] bg-[color:var(--l-bg)] px-4 py-3">
          <div className="relative flex justify-center">
            <Link
              className="inline-flex items-center gap-1.5 text-[13px] font-medium text-[color:var(--l-fg)] transition-colors duration-150 hover:text-[color:var(--l-accent)]"
              href="/blog"
            >
              Check out our{" "}
              <span className="underline underline-offset-2">technical blog</span>
              <ArrowUpRight className="size-3.5" />
            </Link>
          </div>
        </div>

        {/* Navigation */}
        <header className="flex h-16 items-center justify-between gap-4 border-b border-[color:var(--l-border)] bg-[color:var(--l-bg)] px-4 sm:px-6">
          <Link className="flex items-center gap-2.5" href="/">
            <span className="text-[15px] font-semibold tracking-[-0.02em]">CTX11</span>
          </Link>

          <nav className="hidden items-center gap-7 md:flex">
            {NAV_ITEMS.map((item) => (
              <Link
                key={item.label}
                className="text-[14px] font-medium text-[color:var(--l-muted)] transition-colors duration-150 hover:text-[color:var(--l-fg)]"
                href={item.href}
              >
                {item.label}
              </Link>
            ))}
          </nav>

          <div className="flex items-center gap-2">
            <LandingThemeToggle />
            <Link
              className="inline-flex h-10 items-center justify-center px-2 text-[14px] font-medium text-[color:var(--l-fg)] transition-colors duration-150 hover:text-[color:var(--l-muted)]"
              href="/product"
            >
              Get started
            </Link>
          </div>
        </header>

        <main className="flex-1">{children}</main>

        <footer className="flex h-16 items-center justify-between gap-3 bg-[color:var(--l-bg)] px-4 sm:px-6">
          <span className="text-[13px] font-medium text-[color:var(--l-fg)]">CTX11</span>
          <span className="text-[12px] text-[color:var(--l-faint)]">© 2026 CTX11</span>
        </footer>
      </div>
    </div>
  );
}
