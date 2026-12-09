"use client";

import { useMemo, useState } from "react";
import { Building2, CalendarClock, CircleDollarSign, ClipboardList, Send, ShoppingCart, TrendingUp, Truck } from "lucide-react";
import {
  AccountingButton,
  AccountingHeader,
  DetailShell,
  Field,
  MetricTile,
  MiniBars,
  money,
  Panel,
  PriceChange,
  Progress,
  StatusChip,
  Tabs,
} from "./AccountingWorkspace";
import {
  accountingSuppliers,
  bills as initialBills,
  orderGuide,
  purchaseOrders,
  supplierItems,
  type PurchaseOrder,
} from "./data";

type PurchaseView = "guide" | "orders" | "bills" | "suppliers" | "analysis";
type GuideGrouping = "category" | "storage";

const viewItems = [
  { id: "guide", label: "Order guide", count: orderGuide.length },
  { id: "orders", label: "Orders", count: purchaseOrders.length },
  { id: "bills", label: "Bills", count: initialBills.length },
  { id: "suppliers", label: "Vendors" },
  { id: "analysis", label: "Analysis" },
] satisfies Array<{ id: PurchaseView; label: string; count?: number }>;

export default function PurchasesPage() {
  const [view, setView] = useState<PurchaseView>("guide");
  const [grouping, setGrouping] = useState<GuideGrouping>("category");
  const [selectedOrderId, setSelectedOrderId] = useState<string | null>(null);
  const [billRows, setBillRows] = useState(initialBills);
  const [orders, setOrders] = useState(purchaseOrders);

  const selectedOrder = orders.find((order) => order.id === selectedOrderId) ?? null;
  const suggestedTotal = orderGuide.reduce((total, item) => total + item.suggested * item.unitPrice, 0);
  const openBills = billRows.filter((bill) => bill.status !== "Paid");
  const payable = openBills.reduce((total, bill) => total + bill.amount - bill.paid, 0);
  const belowPar = orderGuide.filter((item) => item.onHand < item.par).length;
  const increases = orderGuide.filter((item) => item.change > 0).length;

  const groupedGuide = useMemo(() => {
    const groups = new Map<string, typeof orderGuide>();
    for (const item of orderGuide) {
      const key = grouping === "category" ? item.group : item.storage;
      groups.set(key, [...(groups.get(key) ?? []), item]);
    }
    return [...groups.entries()];
  }, [grouping]);

  const reconciliation = orders.map((order) => ({
    number: order.number,
    supplier: order.supplier,
    orderTotal: order.amount + order.tax + order.delivery,
    invoice: order.invoice,
    matched: order.invoice ? 100 : 0,
  }));

  function sendOrder(id: string) {
    setOrders((current) => current.map((order) => (order.id === id ? { ...order, status: "Sent", vendorIntegration: order.vendorIntegration ?? "Email" } : order)));
  }

  function payBill(id: string, amount: number) {
    setBillRows((current) =>
      current.map((bill) => {
        if (bill.id !== id) return bill;
        const paid = Math.min(bill.amount, bill.paid + amount);
        return { ...bill, paid, status: paid >= bill.amount ? "Paid" : paid > 0 ? "Partial" : bill.status };
      }),
    );
  }

  return (
    <div className="space-y-4">
      <AccountingHeader
        title="Purchases"
        action={
          <>
            <AccountingButton><CalendarClock className="size-3.5" />Schedule payment</AccountingButton>
            <AccountingButton variant="primary"><ShoppingCart className="size-3.5" />Create order</AccountingButton>
          </>
        }
      />

      <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
        <MetricTile label="Suggested order" value={money(suggestedTotal)} detail={`${belowPar} items below par`} tone={belowPar ? "amber" : "emerald"} />
        <MetricTile label="Open payables" value={money(payable)} detail={`${openBills.length} bills`} tone={payable ? "rose" : "emerald"} />
        <MetricTile label="Orders in transit" value={`${orders.filter((order) => order.status === "Sent").length}`} detail="Across outlets" />
        <MetricTile label="Price increases" value={`${increases}`} detail="Order guide items" tone={increases ? "rose" : "emerald"} />
      </div>

      <Tabs items={viewItems} value={view} onChange={setView} />

      {view === "guide" ? (
        <Panel
          title="Order guide"
          action={
            <div className="flex gap-1">
              <AccountingButton onClick={() => setGrouping("category")}>Category</AccountingButton>
              <AccountingButton onClick={() => setGrouping("storage")}>Storage</AccountingButton>
            </div>
          }
          contentClassName="overflow-x-auto"
        >
          <table className="w-full min-w-[1000px] table-fixed text-sm">
            <thead className="bg-slate-50 text-left text-xs text-slate-500">
              <tr>
                <th className="border-b border-slate-100 py-3 pl-4 pr-3 font-medium">{grouping === "category" ? "Category" : "Storage"}</th>
                <th className="border-b border-slate-100 py-3 pr-3 font-medium">Item</th>
                <th className="border-b border-slate-100 py-3 pr-3 font-medium">Matched ingredient</th>
                <th className="border-b border-slate-100 py-3 pr-3 font-medium">SKU</th>
                <th className="border-b border-slate-100 py-3 pr-3 text-right font-medium">On hand</th>
                <th className="border-b border-slate-100 py-3 pr-3 text-right font-medium">Par</th>
                <th className="border-b border-slate-100 py-3 pr-3 text-right font-medium">Desired</th>
                <th className="border-b border-slate-100 py-3 pr-3 text-right font-medium">Suggested</th>
                <th className="border-b border-slate-100 py-3 pr-3 text-right font-medium">Price</th>
                <th className="border-b border-slate-100 py-3 pr-3 text-right font-medium">Change</th>
                <th className="border-b border-slate-100 py-3 pr-4 font-medium">History</th>
              </tr>
            </thead>
            {groupedGuide.map(([group, items]) => (
              <tbody key={group} className="divide-y divide-slate-100">
                <tr className="bg-slate-50/60">
                  <td colSpan={11} className="px-4 py-2 text-xs font-semibold text-slate-600">{group}</td>
                </tr>
                {items.map((item) => (
                  <tr key={item.supplierSku} className="transition-colors hover:bg-slate-50">
                    <td className="py-2.5 pl-4 pr-3 text-slate-500">{item.supplier}</td>
                    <td className="py-2.5 pr-3 font-medium text-slate-900">{item.supplierItem}</td>
                    <td className="py-2.5 pr-3 text-slate-500">{item.ingredient}</td>
                    <td className="py-2.5 pr-3 text-slate-500">{item.supplierSku}</td>
                    <td className="py-2.5 pr-3 text-right tabular-nums">{item.onHand} {item.unit}</td>
                    <td className="py-2.5 pr-3 text-right tabular-nums">{item.par}</td>
                    <td className="py-2.5 pr-3 text-right tabular-nums">{item.desired}</td>
                    <td className="py-2.5 pr-3 text-right font-semibold tabular-nums text-slate-900">{item.suggested || "—"}</td>
                    <td className="py-2.5 pr-3 text-right tabular-nums">{money(item.unitPrice, 2)}</td>
                    <td className="py-2.5 pr-3 text-right"><PriceChange change={item.change} /></td>
                    <td className="py-2.5 pr-4"><MiniBars values={item.priceHistory.map((entry) => entry.unitPrice)} /></td>
                  </tr>
                ))}
              </tbody>
            ))}
          </table>
        </Panel>
      ) : null}

      {view === "orders" ? (
        <Panel title="Purchase orders" contentClassName="overflow-x-auto">
          <table className="w-full min-w-[920px] table-fixed text-sm">
            <thead className="bg-slate-50 text-left text-xs text-slate-500">
              <tr>
                <th className="border-b border-slate-100 py-3 pl-4 pr-3 font-medium">Order</th>
                <th className="border-b border-slate-100 py-3 pr-3 font-medium">Supplier</th>
                <th className="border-b border-slate-100 py-3 pr-3 font-medium">Date</th>
                <th className="border-b border-slate-100 py-3 pr-3 font-medium">Expected</th>
                <th className="border-b border-slate-100 py-3 pr-3 font-medium">Outlet</th>
                <th className="border-b border-slate-100 py-3 pr-3 font-medium">Vendor</th>
                <th className="border-b border-slate-100 py-3 pr-3 text-right font-medium">Total</th>
                <th className="border-b border-slate-100 py-3 pr-3 font-medium">Invoice</th>
                <th className="border-b border-slate-100 py-3 pr-4 font-medium">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {orders.map((order) => (
                <tr key={order.id} onClick={() => setSelectedOrderId(order.id)} className="cursor-pointer transition-colors hover:bg-slate-50">
                  <td className="py-2.5 pl-4 pr-3 font-medium text-slate-900">{order.number}</td>
                  <td className="py-2.5 pr-3 text-slate-500">{order.supplier}</td>
                  <td className="py-2.5 pr-3 text-slate-500">{order.date}</td>
                  <td className="py-2.5 pr-3 text-slate-500">{order.expected}</td>
                  <td className="py-2.5 pr-3 text-slate-500">{order.outlet}</td>
                  <td className="py-2.5 pr-3 text-slate-500">{order.vendorIntegration ?? "—"}</td>
                  <td className="py-2.5 pr-3 text-right tabular-nums">{money(order.amount + order.tax + order.delivery, 2)}</td>
                  <td className="py-2.5 pr-3 text-slate-500">{order.invoice ?? "Unmatched"}</td>
                  <td className="py-2.5 pr-4"><StatusChip label={order.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </Panel>
      ) : null}

      {view === "bills" ? (
        <Panel title="Bill payments" contentClassName="overflow-x-auto">
          <table className="w-full min-w-[880px] table-fixed text-sm">
            <thead className="bg-slate-50 text-left text-xs text-slate-500">
              <tr>
                <th className="border-b border-slate-100 py-3 pl-4 pr-3 font-medium">Supplier</th>
                <th className="border-b border-slate-100 py-3 pr-3 font-medium">Invoice</th>
                <th className="border-b border-slate-100 py-3 pr-3 font-medium">Due</th>
                <th className="border-b border-slate-100 py-3 pr-3 text-right font-medium">Amount</th>
                <th className="border-b border-slate-100 py-3 pr-3 font-medium">Paid</th>
                <th className="border-b border-slate-100 py-3 pr-3 font-medium">Schedule</th>
                <th className="border-b border-slate-100 py-3 pr-3 font-medium">Method</th>
                <th className="border-b border-slate-100 py-3 pr-4 text-right font-medium">Payment</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {billRows.map((bill) => (
                <tr key={bill.id} className="transition-colors hover:bg-slate-50">
                  <td className="py-2.5 pl-4 pr-3 font-medium text-slate-900">{bill.supplier}</td>
                  <td className="py-2.5 pr-3 text-slate-500">{bill.invoice}</td>
                  <td className="py-2.5 pr-3 text-slate-500">{bill.due}</td>
                  <td className="py-2.5 pr-3 text-right tabular-nums">{money(bill.amount, 2)}</td>
                  <td className="w-32 py-2.5 pr-3">
                    <Progress value={(bill.paid / bill.amount) * 100} tone={bill.paid >= bill.amount ? "emerald" : bill.paid > 0 ? "amber" : "slate"} />
                    <p className="mt-1 text-[11px] tabular-nums text-slate-500">{money(bill.paid, 2)}</p>
                  </td>
                  <td className="py-2.5 pr-3 text-slate-500">{bill.scheduled ?? "—"}</td>
                  <td className="py-2.5 pr-3 text-slate-500">{bill.method}</td>
                  <td className="py-2.5 pr-4 text-right">
                    {bill.paid >= bill.amount ? (
                      <StatusChip label="Paid" />
                    ) : (
                      <div className="flex justify-end gap-1.5">
                        <AccountingButton onClick={() => payBill(bill.id, (bill.amount - bill.paid) / 2)}>Partial</AccountingButton>
                        <AccountingButton variant="primary" onClick={() => payBill(bill.id, bill.amount - bill.paid)}>Pay</AccountingButton>
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Panel>
      ) : null}

      {view === "suppliers" ? (
        <Panel title="Vendor management" contentClassName="divide-y divide-slate-100">
          {accountingSuppliers.map((supplier) => (
            <div key={supplier.id} className="grid gap-3 p-4 sm:grid-cols-[1fr_auto] sm:items-center">
              <div className="min-w-0">
                <p className="truncate text-sm font-medium text-slate-900">{supplier.name}</p>
                <p className="mt-0.5 truncate text-[11px] text-slate-500">{supplier.terms} · {supplier.ordering} · {supplier.contact}</p>
              </div>
              <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
                <MetricTile label="Spend" value={money(supplier.spend)} />
                <MetricTile label="Invoices" value={`${supplier.invoices}`} />
                <MetricTile label="On time" value={supplier.onTime === null ? "—" : `${supplier.onTime}%`} tone={supplier.onTime !== null && supplier.onTime >= 90 ? "emerald" : "amber"} />
                <MetricTile label="Increases" value={supplier.priceIncreases === null ? "—" : `${supplier.priceIncreases}`} tone={supplier.priceIncreases ? "rose" : "emerald"} />
              </div>
            </div>
          ))}
        </Panel>
      ) : null}

      {view === "analysis" ? (
        <div className="grid gap-3 xl:grid-cols-[1fr_1fr]">
          <Panel title="Purchasing against invoices" contentClassName="space-y-3 p-4">
            {reconciliation.map((row) => (
              <div key={row.number}>
                <div className="flex items-center justify-between gap-3 text-sm">
                  <span className="font-medium text-slate-900">{row.number}</span>
                  <span className="tabular-nums text-slate-500">{row.invoice ?? "Unmatched"}</span>
                </div>
                <div className="mt-1.5"><Progress value={row.matched} tone={row.matched ? "emerald" : "amber"} /></div>
              </div>
            ))}
          </Panel>
          <Panel title="Vendor spend and history" contentClassName="space-y-3 p-4">
            {accountingSuppliers.map((supplier) => {
              const total = accountingSuppliers.reduce((sum, item) => sum + item.spend, 0);
              return (
                <div key={supplier.id}>
                  <div className="flex justify-between text-sm"><span className="text-slate-600">{supplier.name}</span><span className="tabular-nums">{money(supplier.spend)}</span></div>
                  <div className="mt-1.5"><Progress value={(supplier.spend / total) * 100} /></div>
                </div>
              );
            })}
            <div className="grid grid-cols-3 gap-3 pt-1">
              <MetricTile label="Spend" value={money(accountingSuppliers.reduce((sum, supplier) => sum + supplier.spend, 0))} />
              <MetricTile label="Items" value={`${supplierItems.length}`} />
              <MetricTile label="Increases" value={accountingSuppliers.every((supplier) => supplier.priceIncreases === null) ? "—" : `${accountingSuppliers.reduce((sum, supplier) => sum + (supplier.priceIncreases ?? 0), 0)}`} tone="rose" />
            </div>
          </Panel>
        </div>
      ) : null}

      {selectedOrder ? <OrderDetail order={selectedOrder} onClose={() => setSelectedOrderId(null)} onSend={() => sendOrder(selectedOrder.id)} /> : null}
    </div>
  );
}

function OrderDetail({ order, onClose, onSend }: { order: PurchaseOrder; onClose: () => void; onSend: () => void }) {
  return (
    <div>
      <DetailShell label={`Purchase order ${order.number}`} onClose={onClose}>
        <div className="mt-4 flex flex-wrap items-start justify-between gap-4">
          <div>
            <h3 className="font-display text-xl tracking-tight text-slate-900">Purchase order {order.number}</h3>
            <p className="mt-1 text-sm text-slate-500">{order.supplier} · {order.outlet}</p>
          </div>
          <div className="flex items-center gap-2">
            <StatusChip label={order.status} />
            <AccountingButton variant="primary" onClick={onSend}><Send className="size-3.5" />Send vendor order</AccountingButton>
          </div>
        </div>

        <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-6">
          <Field label="Date" value={order.date} />
          <Field label="Expected" value={order.expected} />
          <Field label="Outlet" value={order.outlet} />
          <Field label="Vendor integration" value={order.vendorIntegration ?? "Not connected"} />
          <Field label="Invoice" value={order.invoice ?? "Unmatched"} />
          <Field label="Accounting" value="QuickBooks" />
        </div>

        <div className="mt-4 overflow-hidden rounded-lg border border-slate-100">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[680px] table-fixed text-sm">
              <thead className="bg-slate-50 text-left text-xs text-slate-500">
                <tr>
                  <th className="border-b border-slate-100 py-3 pl-4 pr-3 font-medium">Item</th>
                  <th className="border-b border-slate-100 py-3 pr-3 font-medium">Ingredient</th>
                  <th className="border-b border-slate-100 py-3 pr-3 text-right font-medium">Quantity</th>
                  <th className="border-b border-slate-100 py-3 pr-3 text-right font-medium">Unit price</th>
                  <th className="border-b border-slate-100 py-3 pr-4 text-right font-medium">Total</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {order.lines.map((line) => (
                  <tr key={line.supplierItem} className="transition-colors hover:bg-slate-50">
                    <td className="py-2.5 pl-4 pr-3 font-medium text-slate-900">{line.supplierItem}</td>
                    <td className="py-2.5 pr-3 text-slate-500">{line.ingredient}</td>
                    <td className="py-2.5 pr-3 text-right tabular-nums">{line.suggested} {line.unit}</td>
                    <td className="py-2.5 pr-3 text-right tabular-nums">{money(line.unitPrice, 2)}</td>
                    <td className="py-2.5 pr-4 text-right font-semibold tabular-nums">{money(line.total, 2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Field label="Goods" value={money(order.amount, 2)} />
          <Field label="Tax" value={money(order.tax, 2)} />
          <Field label="Delivery" value={money(order.delivery, 2)} />
          <Field label="Total" value={money(order.amount + order.tax + order.delivery, 2)} />
        </div>
      </DetailShell>
    </div>
  );
}

