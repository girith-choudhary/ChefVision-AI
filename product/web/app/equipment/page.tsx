import type { Metadata } from "next";
import WorkspaceShell from "@/components/layout/WorkspaceShell";
import EquipmentPageView from "@/components/inventory/EquipmentPage";

export const metadata: Metadata = {
  title: "Equipment · ChefVision AI",
};

export default function EquipmentRoute() {
  return (
    <WorkspaceShell>
      <EquipmentPageView />
    </WorkspaceShell>
  );
}
