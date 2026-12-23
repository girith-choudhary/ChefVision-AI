import type { Metadata } from "next";
import LandingPage from "@/components/landing/LandingPage";

export const metadata: Metadata = {
  title: "CTX11 · AI Agents for Restaurant Operators",
  description:
    "One control pane to create, manage, and evaluate hundreds of restaurant agents — voice, vision, inventory, forecasting, accounting, and 360 tracing.",
};

export default function Page() {
  return <LandingPage />;
}
