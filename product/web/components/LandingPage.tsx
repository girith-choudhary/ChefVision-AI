import Link from "next/link";
import ShapeHero, { type HeroShape } from "@/components/kokonutui/shape-hero";

const pill = "h-12 px-6 text-base font-medium tracking-tight";

const shapes: HeroShape[] = [
  { id: "kitchen", content: "Kitchen Intelligence", className: `${pill} bg-emerald-500 text-white` },
  { id: "inventory", content: "Inventory", className: `${pill} border border-slate-200 bg-white text-slate-900` },
  { id: "purchasing", content: "Purchasing", className: `${pill} bg-slate-900 text-white` },
  { id: "service", content: "Service", className: `${pill} border border-slate-200 bg-white text-slate-900` },
  { id: "monitoring", content: "24/7 Monitoring", className: `${pill} bg-emerald-500 text-white` },
  { id: "agents", content: "Autonomous Agents", className: `${pill} border border-slate-200 bg-white text-slate-900` },
  { id: "dot-1", className: "size-10 bg-slate-900 text-white" },
  { id: "dot-2", className: "size-14 bg-emerald-500 text-white" },
  { id: "dot-3", className: "size-12 border border-slate-200 bg-white" },
];

export default function LandingPage() {
  return (
    <ShapeHero
      className="min-h-screen bg-white text-slate-900 [&_h1]:font-normal"
      title="AI Back of House for Restaurants"
      description={null}
      actions={
        <Link
          href="/product"
          className="inline-flex h-10 items-center rounded-full border border-slate-200 bg-white px-5 text-base font-medium text-slate-700 transition-colors hover:border-slate-300 hover:text-slate-900"
        >
          Try Now
        </Link>
      }
      shapes={shapes}
      fill={0.22}
    />
  );
}
