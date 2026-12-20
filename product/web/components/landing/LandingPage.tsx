import Link from "next/link";
import ShapeHero from "@/components/kokonutui/shape-hero";
import { pills } from "./pills";

export default function LandingPage() {
  return (
    <ShapeHero
      className="min-h-screen bg-app-bg text-app-fg dark:bg-app-bg dark:text-app-fg [&_h1]:font-normal"
      title="AI Back of House for Restaurants"
      titleClassName="text-[2.75rem] sm:text-[4.5rem]"
      description={null}
      actions={
        <Link
          href="/product"
          className="inline-flex h-10 items-center rounded-full border border-slate-200 bg-white px-5 text-base font-medium text-slate-700 transition-colors hover:border-slate-300 hover:text-slate-900"
        >
          Try Now
        </Link>
      }
      shapes={pills}
      fill={0.22}
    />
  );
}
