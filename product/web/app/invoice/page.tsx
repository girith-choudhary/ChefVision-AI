import type { Metadata } from "next";
import WorkspaceShell from "@/components/layout/WorkspaceShell";
import InvoicesPage from "@/components/accounting/InvoicesPage";

export const metadata: Metadata = {
  title: "Invoices · ChefVision AI",
};

export default function InvoicePage() {
  return (
    <WorkspaceShell>
      <InvoicesPage />
    </WorkspaceShell>
  );
}
