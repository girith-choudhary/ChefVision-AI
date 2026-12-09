import type { Metadata } from "next";
import { notFound } from "next/navigation";

import AppWorkspace from "@/components/layout/Workspace.ui";
import { navIdsByRouteSegment } from "@/components/layout/workspace-routes";

export async function generateMetadata({
  params,
}: {
  params: Promise<{ tab: string }>;
}): Promise<Metadata> {
  const { tab } = await params;
  const navId = navIdsByRouteSegment[tab];

  return { title: navId ? "ChefVision AI · Back-of-House CRM" : "Not Found · ChefVision AI" };
}

export default async function ProductTabPage({
  params,
}: {
  params: Promise<{ tab: string }>;
}) {
  const { tab } = await params;
  const navId = navIdsByRouteSegment[tab];

  if (!navId) notFound();

  return <AppWorkspace initialPage={navId} />;
}
