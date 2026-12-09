import type { Metadata } from "next";
import LandingPage from "@/components/landing/LandingPage";

export const metadata: Metadata = {
  title: "ChefVizion AI · Autonomous Back of House for Restaurants",
  description:
    "Autonomous back of house for restaurants: kitchen dispatch, dynamic table pacing, smart inventory, and zero-waste prep.",
};

export default function Page() {
  return <LandingPage />;
}
