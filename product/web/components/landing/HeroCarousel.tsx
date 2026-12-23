"use client";

import { useEffect, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { Phone } from "lucide-react";

const SLIDE_MS = 5000;

const SLIDES = [
  {
    image: "/landing/back-of-house.webp",
    alt: "Chef plating a dish in a busy restaurant kitchen",
    label: "Kitchen dispatch",
    agent: "Maya",
    role: "Kitchen Ops Agent · Live",
    quote:
      "Table 12 just sat — I re-sequenced prep and flagged two low-stock items for ordering.",
  },
  {
    image: "/landing/inventory-management.webp",
    alt: "Chef with a clipboard checking dry storage shelves",
    label: "Inventory & forecasting",
    agent: "Atlas",
    role: "Inventory Agent · Live",
    quote:
      "Two cases of romaine are short for Friday — I drafted a purchase order for approval.",
  },
  {
    image: "/landing/ai-accounting.webp",
    alt: "Restaurant back office desk with invoices, calculator, and a laptop",
    label: "Agentic accounting",
    agent: "Ledger",
    role: "Accounting Agent · Live",
    quote: "Invoice #2041 matches its PO — coded to produce and queued for payment.",
  },
  {
    image: "/landing/forecasting.webp",
    alt: "Chef reviewing a forecast chart on a tablet in the kitchen",
    label: "Forecasting",
    agent: "Pulse",
    role: "Forecasting Agent · Live",
    quote: "Saturday covers are trending +18% — I raised prep and staffing to match.",
  },
];

export default function HeroCarousel() {
  const [index, setIndex] = useState(0);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setIndex((current) => (current + 1) % SLIDES.length);
    }, SLIDE_MS);
    return () => window.clearTimeout(timer);
  }, [index]);

  const slide = SLIDES[index];

  return (
    <div className="relative min-h-[420px] overflow-hidden rounded-[12px] border border-[color:var(--l-border)] bg-[color:var(--l-surface)] lg:col-span-7 lg:min-h-[560px]">
      {SLIDES.map((item, i) => (
        <Image
          key={item.image}
          alt={item.alt}
          className={`object-cover transition-opacity duration-700 ease-out ${
            i === index ? "opacity-100" : "opacity-0"
          }`}
          fill
          priority={i === 0}
          sizes="(min-width: 1200px) 690px, (min-width: 1024px) 58vw, 100vw"
          src={item.image}
        />
      ))}

      <div className="absolute inset-x-0 top-0 flex items-center gap-3 bg-linear-to-b from-black/35 to-transparent p-4 pb-10">
        <div className="flex flex-1 items-center gap-1.5">
          {SLIDES.map((item, i) => (
            <span key={item.image} className="h-1 flex-1 overflow-hidden rounded-full bg-white/30">
              <span
                className="block h-full rounded-full bg-white"
                style={{
                  width: i < index ? "100%" : i === index ? undefined : "0%",
                  animation:
                    i === index ? `landing-progress ${SLIDE_MS}ms linear forwards` : undefined,
                }}
              />
            </span>
          ))}
        </div>
        <span
          key={slide.label}
          className="animate-[landing-fade_300ms_ease-out] rounded-[6px] border border-black/[0.06] bg-[color:var(--l-glass)] px-2.5 py-1 text-[12px] font-medium text-[color:var(--l-glass-fg)] shadow-[0_4px_16px_rgba(0,0,0,0.08)]"
        >
          {slide.label}
        </span>
      </div>

      <div
        key={slide.quote}
        className="absolute left-4 top-20 max-w-[270px] animate-[landing-fade_300ms_ease-out] rounded-[10px] border border-black/[0.06] bg-[color:var(--l-glass)] p-3.5 shadow-[0_4px_16px_rgba(0,0,0,0.08)] sm:left-5"
      >
        <p className="text-[11px] font-medium uppercase tracking-[0.08em] text-[color:var(--l-glass-muted)]">
          {slide.agent} · {slide.role}
        </p>
        <p className="mt-1.5 text-[13px] leading-[1.45] text-[color:var(--l-glass-fg)]">
          {slide.quote}
        </p>
      </div>

      <div className="absolute inset-x-0 bottom-0 flex flex-wrap items-end justify-between gap-3 bg-linear-to-t from-black/70 via-black/25 to-transparent p-4 pt-24 sm:p-5">
        <div className="flex items-center gap-3">
          <span className="flex size-10 items-center justify-center rounded-full border border-white/40 bg-[color:var(--l-accent)] text-[13px] font-semibold text-white">
            {slide.agent.charAt(0)}
          </span>
          <div>
            <p className="text-[14px] font-medium leading-tight text-white">{slide.agent}</p>
            <p className="text-[12px] leading-tight text-white/75">{slide.role}</p>
          </div>
        </div>
        <Link
          className="inline-flex h-10 items-center gap-2 rounded-full bg-[color:var(--l-glass)] px-4 text-[13px] font-medium text-[color:var(--l-glass-fg)] shadow-[0_4px_16px_rgba(0,0,0,0.08)] transition-colors duration-150 hover:bg-white/90"
          href="/product"
        >
          <Phone className="size-3.5" />
          Talk to {slide.agent}
        </Link>
      </div>
    </div>
  );
}
