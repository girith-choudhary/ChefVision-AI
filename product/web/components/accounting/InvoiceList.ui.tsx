import { useState } from "react";
import { TabSwitch } from "@/components/kokonutui/tab-switch";

type Invoice = {
  id: string;
  vendor: string;
  date: string;
  amount: number;
  status: "pending" | "approved" | "paid";
};

type PurchaseOrder = {
  id: string;
  vendor: string;
  date: string;
  amount: number;
  status: "pending" | "approved" | "paid";
};

const invoices: Invoice[] = [
  {
    id: "INV-1042",
    vendor: "Coastal Produce",
    date: "Mar 4",
    amount: 1284.5,
    status: "pending",
  },
  {
    id: "INV-1041",
    vendor: "Northbay Meats",
    date: "Mar 3",
    amount: 2467.0,
    status: "approved",
  },
  {
    id: "INV-1040",
    vendor: "Kitchen Supply Co.",
    date: "Mar 2",
    amount: 318.75,
    status: "paid",
  },
];

const purchaseOrders: PurchaseOrder[] = [
  {
    id: "PO-2208",
    vendor: "Coastal Produce",
    date: "Mar 6",
    amount: 1840.25,
    status: "pending",
  },
  {
    id: "PO-2207",
    vendor: "Northbay Meats",
    date: "Mar 5",
    amount: 918.0,
    status: "approved",
  },
  {
    id: "PO-2206",
    vendor: "Kitchen Supply Co.",
    date: "Mar 4",
    amount: 452.5,
    status: "paid",
  },
];

const statusStyles = {
  pending: "bg-app-hover text-app-muted",
  approved: "bg-app-accent-soft text-app-accent-strong",
  paid: "bg-app-active text-app-fg",
};

export default function InvoiceListUi() {
  const [activeTab, setActiveTab] = useState<"invoices" | "purchase-orders">("invoices");
  const rows = activeTab === "invoices" ? invoices : purchaseOrders;

  return (
    <div className="w-full py-2">
      <div className="overflow-hidden rounded-2xl bg-app-hover">
        <div className="flex items-center justify-between border-b border-app-border px-4 py-3">
          <div className="flex items-center">
            <TabSwitch
              id="accounting-list"
              onChange={setActiveTab}
              options={[
                { label: "Invoices", value: "invoices" },
                { label: "Purchase Orders", value: "purchase-orders" },
              ]}
              value={activeTab}
            />
          </div>
        </div>
        <ul className="app-scrollbar max-h-48 divide-y divide-app-border overflow-y-auto">
          {rows.map((row) => (
            <li className="flex h-16 items-center gap-3 px-4" key={row.id}>
              <div className="min-w-0 flex-1">
                <div className="truncate text-sm font-medium text-app-fg">{row.vendor}</div>
                <div className="text-xs text-app-muted">
                  {row.id} · {row.date}
                </div>
              </div>
              <span
                className={`rounded-full px-2 py-0.5 text-app font-medium capitalize ${statusStyles[row.status]}`}
              >
                {row.status}
              </span>
              <span className="w-24 text-right text-sm font-semibold tabular-nums text-app-fg">
                ${row.amount.toLocaleString("en-US", { minimumFractionDigits: 2 })}
              </span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
