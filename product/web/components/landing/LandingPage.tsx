import Link from "next/link";
import {
  Activity,
  BadgeCheck,
  Boxes,
  Calculator,
  LayoutDashboard,
  Radar,
  ScanEye,
  type LucideIcon,
} from "lucide-react";
import { cn } from "@/lib/utils";
import HeroCarousel from "./HeroCarousel";
import LandingShell, { GridNodes } from "./LandingShell";

const FEATURES: { title: string; description: string; icon: LucideIcon }[] = [
  {
    title: "AI Agent Control Pane",
    description:
      "Create, manage, and evaluate 100s of agents to improve productivity and reduce staff workload.",
    icon: LayoutDashboard,
  },
  {
    title: "Monitor Progress",
    description: "Inspect bottlenecks and get improvement plans.",
    icon: Activity,
  },
  {
    title: "Voice AI & Vision AI",
    description: "Handsfree operation across the kitchen line, phones, and front of house.",
    icon: ScanEye,
  },
  {
    title: "Inventory & Forecasting",
    description: "Track inventory and automate forecasting.",
    icon: Boxes,
  },
  {
    title: "Agentic Accounting",
    description: "Use agents to streamline accounting.",
    icon: Calculator,
  },
  {
    title: "360 Tracing",
    description: "Complete overview of every agent run.",
    icon: Radar,
  },
];

const PRIMARY_BUTTON =
  "inline-flex h-10 items-center justify-center rounded-[8px] bg-[color:var(--l-accent)] px-4 text-[14px] font-medium text-[color:var(--l-on-accent)] transition-colors duration-150 hover:bg-[color:var(--l-accent-strong)]";

export default function LandingPage() {
  return (
    <LandingShell>
      {/* Split hero */}
      <section className="relative grid grid-cols-1 gap-3 border-b border-[color:var(--l-border)] bg-[color:var(--l-surface)] p-3 lg:grid-cols-12">
        <GridNodes />

        <div className="flex flex-col rounded-[12px] border border-[color:var(--l-border)] bg-[color:var(--l-bg)] p-6 sm:p-8 lg:col-span-5 lg:p-10">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-[6px] border border-[color:var(--l-border)] bg-[color:var(--l-bg)] px-2.5 py-1 text-[12px] font-medium text-[color:var(--l-muted)]">
              <BadgeCheck className="size-3.5 text-[color:var(--l-accent)]" />
              Built for Restaurant Operators
            </span>
          </div>

          <h1 className="mt-8 text-[clamp(2.5rem,4.5vw,4rem)] font-light leading-[1.05] tracking-[-0.04em] text-[color:var(--l-fg)]">
            AI Agents for
            <span className="block">Restaurant Operators</span>
          </h1>

          <div className="mt-auto pt-10">
            <div className="flex flex-wrap items-center gap-2.5">
              <Link className={cn(PRIMARY_BUTTON, "h-11 px-5")} href="/product">
                Try for free
              </Link>
            </div>
            <p className="mt-3 text-[12px] text-[color:var(--l-faint)]">
              Free credit on signup, no sales call needed
            </p>
          </div>
        </div>

        <HeroCarousel />
      </section>

      {/* Features */}
      <section
        className="relative border-b border-[color:var(--l-border)] bg-[color:var(--l-bg)] px-4 py-14 sm:px-8 lg:px-10 lg:py-20"
        id="features"
      >
        <GridNodes />
        <div className="max-w-[640px]">
          <p className="text-[12px] font-medium uppercase tracking-[0.14em] text-[color:var(--l-accent)]">
            Platform
          </p>
          <h2 className="mt-3 text-[clamp(2rem,3vw,2.75rem)] font-normal leading-[1.15] tracking-[-0.025em] text-[color:var(--l-fg)]">
            The control pane for restaurant agents
          </h2>
          <p className="mt-4 text-[16px] leading-[1.6] text-[color:var(--l-muted)]">
            Create, manage, and evaluate every agent in one place — with a complete view of
            every run.
          </p>
        </div>

        <div className="mt-10 grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map((feature) => (
            <article
              key={feature.title}
              className="flex flex-col rounded-[12px] border border-[color:var(--l-border)] bg-[color:var(--l-bg)] p-6"
            >
              <span className="flex size-9 items-center justify-center rounded-[8px] border border-[color:var(--l-border)] bg-[color:var(--l-surface)] text-[color:var(--l-accent)]">
                <feature.icon className="size-4" />
              </span>
              <h3 className="mt-5 text-[17px] font-medium leading-[1.3] tracking-[-0.015em] text-[color:var(--l-fg)]">
                {feature.title}
              </h3>
              <p className="mt-2 text-[14px] leading-[1.55] text-[color:var(--l-muted)]">
                {feature.description}
              </p>
            </article>
          ))}
        </div>
      </section>

      {/* Closing CTA */}
      <section
        className="relative border-b border-[color:var(--l-border)] bg-[color:var(--l-surface)] px-4 py-8 sm:px-8 lg:px-10"
        id="cta"
      >
        <div className="flex flex-col items-start justify-between gap-6 rounded-[12px] border border-[color:var(--l-border)] bg-[color:var(--l-bg)] p-6 sm:p-8 lg:flex-row lg:items-center">
          <div>
            <h2 className="text-[clamp(1.75rem,2.5vw,2.25rem)] font-normal leading-[1.15] tracking-[-0.025em] text-[color:var(--l-fg)]">
              Run your restaurant with agents.
            </h2>
            <p className="mt-2 text-[15px] leading-[1.5] text-[color:var(--l-muted)]">
              Start with one agent. Scale to hundreds from a single control pane.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2.5">
            <Link className={PRIMARY_BUTTON} href="/product">
              Try for free
            </Link>
          </div>
        </div>
      </section>
    </LandingShell>
  );
}
