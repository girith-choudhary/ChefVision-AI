"use client";

import { useRef, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { AnimatePresence, motion, useMotionValueEvent, useScroll } from "motion/react";
import BrandLink from "@/components/layout/BrandLink";
import ThemeToggle from "@/components/layout/ThemeToggle";
import StateRuler from "./StateRuler";

const TITLES = [
  { lead: "AI Back of House", accent: "for Restaurants", image: "/landing/back-of-house.webp" },
  { lead: "Inventory Management", image: "/landing/inventory-management.webp" },
  { lead: "AI Accounting", image: "/landing/ai-accounting.webp" },
  { lead: "Forecasting", image: "/landing/forecasting.webp" },
];

export default function LandingPage() {
  const scrollRef = useRef<HTMLElement>(null);
  const trackRef = useRef<HTMLDivElement>(null);
  const { scrollYProgress } = useScroll({
    container: scrollRef,
    target: trackRef,
    offset: ["start start", "end end"],
  });
  const [index, setIndex] = useState(0);

  useMotionValueEvent(scrollYProgress, "change", (value) => {
    setIndex(Math.min(TITLES.length - 1, Math.floor(value * TITLES.length)));
  });

  const title = TITLES[index];

  return (
    <main
      className="app-scrollbar relative h-dvh overflow-y-auto bg-app-bg text-app-fg"
      ref={scrollRef}
    >
      <div className="fixed top-5 left-5 z-20">
        <BrandLink />
      </div>

      <div className="fixed top-5 right-5 z-20">
        <ThemeToggle />
      </div>

      <StateRuler progress={scrollYProgress} states={TITLES.length} />

      <div ref={trackRef} className="h-[400vh]">
        <div className="sticky top-0 flex h-dvh flex-col items-center overflow-hidden px-6 pt-16 text-center sm:px-10">
          <div className="grid min-h-[2.1em] w-full items-end justify-items-center text-[clamp(3rem,8vw,6rem)] leading-[1.05]">
            <AnimatePresence initial={false}>
              <motion.h1
                key={index}
                animate={{ opacity: 1, y: 0 }}
                className="col-start-1 row-start-1 font-display font-medium tracking-tight text-balance"
                exit={{ opacity: 0, y: -24 }}
                initial={{ opacity: 0, y: 24 }}
                transition={{ duration: 0.35, ease: [0.23, 1, 0.32, 1] }}
              >
                {title.lead}
                {title.accent ? (
                  <span className="block italic text-app-accent">{title.accent}</span>
                ) : null}
              </motion.h1>
            </AnimatePresence>
          </div>

          <Link
            href="/product"
            className="mt-8 inline-flex h-11 items-center rounded-full bg-app-accent px-6 text-[0.95rem] font-medium text-app-accent-foreground transition-colors hover:bg-app-accent-strong"
          >
            Try Now
          </Link>

          <div
            aria-hidden="true"
            className="relative mt-8 aspect-square w-full max-w-[min(88vw,36rem)] overflow-hidden rounded-[2.5rem] bg-app-hover"
          >
            <AnimatePresence initial={false}>
              <motion.div
                key={index}
                animate={{ opacity: 1, scale: 1 }}
                className="absolute inset-0"
                exit={{ opacity: 0, scale: 0.99 }}
                initial={{ opacity: 0, scale: 1.02 }}
                transition={{ duration: 0.5, ease: [0.23, 1, 0.32, 1] }}
              >
                <Image
                  alt=""
                  className="object-cover"
                  fill
                  priority={index === 0}
                  sizes="(min-width: 640px) 36rem, 88vw"
                  src={title.image}
                />
              </motion.div>
            </AnimatePresence>
          </div>
        </div>
      </div>
    </main>
  );
}
