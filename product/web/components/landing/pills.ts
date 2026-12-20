import type { HeroShape } from "@/components/kokonutui/shape-hero";

const glass =
  "text-app-fg bg-app-fg/5 backdrop-blur-md backdrop-brightness-110 backdrop-saturate-150 ring-1 ring-app-border shadow-md shadow-app-fg/10";
const pill = `${glass} h-12 px-6 text-base font-medium tracking-tight`;

export const pills: HeroShape[] = [
  { id: "kitchen", content: "Kitchen Intelligence", className: pill },
  { id: "inventory", content: "Inventory", className: pill },
  { id: "purchasing", content: "Purchasing", className: pill },
  { id: "service", content: "Service", className: pill },
  { id: "monitoring", content: "24/7 Monitoring", className: pill },
  { id: "agents", content: "Autonomous Agents", className: pill },
  { id: "recipes", content: "Recipes", className: pill },
  { id: "food-cost", content: "Food Cost", className: pill },
  { id: "accounting", content: "Accounting", className: pill },
  { id: "forecasting", content: "Forecasting", className: pill },
  { id: "labor", content: "Labor", className: pill },
  { id: "waste", content: "Waste Control", className: pill },
  { id: "dot-1", className: `${glass} size-10` },
  { id: "dot-2", className: `${glass} size-14` },
  { id: "dot-3", className: `${glass} size-12` },
];
