"use client";

import { useState } from "react";

import InventoryHeader, {
  type InventoryTab,
  type InventoryView,
} from "./InventoryHeader";
import DocumentsView from "./DocumentsView";
import StockOverview from "./StockOverview";

export default function InventoryPage() {
  const [tab, setTab] = useState<InventoryTab>("stock");
  const [view, setView] = useState<InventoryView>("overview");

  const handleTabChange = (next: InventoryTab) => {
    setTab(next);
    setView("overview");
  };

  return (
    <div className="space-y-3">
      <InventoryHeader
        onTabChange={handleTabChange}
        onViewChange={setView}
        tab={tab}
        view={view}
      />
      <div className="px-1">
        {tab === "stock" && view === "overview" ? <StockOverview /> : null}
        {view === "documents" ? <DocumentsView /> : null}
      </div>
    </div>
  );
}
