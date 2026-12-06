"use client";

import { useMemo, useRef, useState } from "react";
import { Check, FileUp, Send } from "lucide-react";
import {
  AccountingButton,
  AccountingHeader,
  DetailShell,
  Field,
  MiniBars,
  money,
  Panel,
  Progress,
  StatusChip,
} from "./AccountingWorkspace";
import { accountingSuppliers, invoices, supplierItems, type Invoice, type Supplier } from "./data";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

type UploadedDocumentResult = {
  id: number;
  filename: string;
  classification: string;
  classification_confidence: number;
  target_table: string | null;
  target_id: number | null;
  classification_data: Record<string, unknown>;
  routing_error: string | null;
};

export default function InvoicesPage() {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [selectedSupplierId, setSelectedSupplierId] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadResult, setUploadResult] = useState<UploadedDocumentResult | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const selected = invoices.find((invoice) => invoice.id === selectedId) ?? null;
  const selectedSupplier = accountingSuppliers.find((supplier) => supplier.id === selectedSupplierId) ?? null;

  type Concern = { title: string; detail: string; onClick: () => void };
  const concerns: Concern[] = useMemo(() => {
    const items: Concern[] = [];
    for (const invoice of invoices) {
      const issues = invoice.lines.filter(
        (line) => !line.ingredient || line.confidence < 90 || line.unitPrice > line.previousUnitPrice,
      );
      if (invoice.status === "Needs review" && issues.length > 0) {
        const highlights = issues.slice(0, 2).map((line) => {
          if (!line.ingredient) return `${line.supplierItem} unmatched`;
          if (line.confidence < 90) return `${line.ingredient} ${line.confidence}% match`;
          return `${line.supplierItem} up ${money(line.unitPrice - line.previousUnitPrice, 2)}`;
        });
        items.push({
          title: `${invoice.number} needs review`,
          detail: highlights.join(" · ") + (issues.length > 2 ? ` · +${issues.length - 2} more` : ""),
          onClick: () => setSelectedId(invoice.id),
        });
      }
    }
    for (const item of supplierItems) {
      for (const supplier of item.suppliers) {
        if (supplier.change > 0) {
          items.push({
            title: `${item.ingredient} up ${supplier.change.toFixed(1)}%`,
            detail: `${supplier.name} · ${money(supplier.unitPrice, 2)} / ${item.unit}`,
            onClick: () => setSelectedSupplierId(accountingSuppliers.find((s) => s.name === supplier.name)?.id ?? null),
          });
        }
      }
    }
    return items;
  }, [setSelectedId, setSelectedSupplierId]);

  const uploadDocument = async (file: File) => {
    setUploading(true);
    setUploadError(null);
    setUploadResult(null);
    try {
      const body = new FormData();
      body.append("restaurant_id", "1");
      body.append("file", file, file.name);
      const response = await fetch(`${API_URL}/accounting/documents/upload`, { method: "POST", body });
      const payload = await response.json();
      if (!response.ok) throw new Error(typeof payload.detail === "string" ? payload.detail : `Upload failed with status ${response.status}`);
      setUploadResult(payload as UploadedDocumentResult);
    } catch (error) {
      setUploadError(error instanceof Error ? error.message : "Document upload failed.");
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="space-y-4">
      <AccountingHeader
        title="Invoices"
        action={
          <>
            <AccountingButton>
              <span onClick={() => fileInputRef.current?.click()} className="inline-flex items-center gap-1.5">
                <FileUp className="size-3.5" />
                Upload
              </span>
            </AccountingButton>
            <AccountingButton variant="primary">
              <Send className="size-3.5" />
              Send to QuickBooks
            </AccountingButton>
          </>
        }
      />

      <input
        ref={fileInputRef}
        type="file"
        className="hidden"
        onChange={(event) => {
          const file = event.target.files?.[0];
          if (file) void uploadDocument(file);
          event.target.value = "";
        }}
      />

      {uploading || uploadResult || uploadError ? (
        <div className={`rounded-xl border px-4 py-3 text-sm ${
          uploadError ? "border-rose-100 bg-rose-50 text-rose-700"
            : uploadResult ? "border-emerald-100 bg-emerald-50 text-emerald-700"
            : "border-slate-100 bg-white text-slate-600"
        }`}>
          {uploading ? "Parsing document with Reducto…" : uploadError ?? (
            <span>
              {uploadResult?.filename} classified as {uploadResult?.classification}
              {uploadResult?.target_table ? ` · stored in ${uploadResult.target_table}` : " · stored as-is"}
              {uploadResult?.routing_error ? ` · routing issue: ${uploadResult.routing_error}` : ""}
            </span>
          )}
        </div>
      ) : null}

      <Panel title="To do" contentClassName="p-4">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          {concerns.map((concern) => (
            <button
              key={concern.title}
              type="button"
              onClick={concern.onClick}
              className="rounded-xl border border-slate-100 p-3 text-left transition-colors hover:bg-slate-50"
            >
              <p className="text-sm font-medium text-slate-900">{concern.title}</p>
              <p className="mt-1 text-xs text-slate-500">{concern.detail}</p>
            </button>
          ))}
          {concerns.length === 0 ? (
            <p className="text-sm text-slate-500 sm:col-span-2">Nothing needs attention.</p>
          ) : null}
        </div>
      </Panel>

      <Panel title="Invoice register" contentClassName="overflow-x-auto">
        <table className="w-full min-w-[860px] table-fixed text-sm">
          <thead className="bg-slate-50 text-left text-xs text-slate-500">
            <tr>
              <th className="border-b border-slate-100 py-3 pl-4 pr-3 font-medium">Invoice</th>
              <th className="border-b border-slate-100 py-3 pr-3 font-medium">Supplier</th>
              <th className="border-b border-slate-100 py-3 pr-3 font-medium">Date</th>
              <th className="border-b border-slate-100 py-3 pr-3 font-medium">Source</th>
              <th className="border-b border-slate-100 py-3 pr-3 font-medium">PO</th>
              <th className="border-b border-slate-100 py-3 pr-3 text-right font-medium">Amount</th>
              <th className="border-b border-slate-100 py-3 pr-3 font-medium">Extraction</th>
              <th className="border-b border-slate-100 py-3 pr-4 font-medium">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {invoices.map((invoice) => (
              <tr key={invoice.id} onClick={() => setSelectedId(invoice.id)} className="cursor-pointer transition-colors hover:bg-slate-50">
                <td className="py-2.5 pl-4 pr-3 font-medium text-slate-900">{invoice.number}</td>
                <td className="py-2.5 pr-3 text-slate-500">
                  <button
                    type="button"
                    onClick={(event) => {
                      event.stopPropagation();
                      setSelectedId(null);
                      setSelectedSupplierId(accountingSuppliers.find((supplier) => supplier.name === invoice.supplier)?.id ?? null);
                    }}
                    className="rounded text-left text-slate-600 underline decoration-slate-300 decoration-dotted underline-offset-2 transition-colors hover:text-slate-900 hover:decoration-slate-500"
                  >
                    {invoice.supplier}
                  </button>
                </td>
                <td className="py-2.5 pr-3 text-slate-500">{invoice.date}</td>
                <td className="py-2.5 pr-3 text-slate-500">{invoice.source}</td>
                <td className="py-2.5 pr-3 text-slate-500">{invoice.purchaseOrder ?? "—"}</td>
                <td className="py-2.5 pr-3 text-right tabular-nums text-slate-900">{money(invoice.total, 2)}</td>
                <td className="w-24 py-2.5 pr-3"><Progress value={invoice.extraction} tone={invoice.extraction >= 95 ? "emerald" : "amber"} /></td>
                <td className="py-2.5 pr-4"><StatusChip label={invoice.status} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </Panel>

      {selected ? <InvoiceDetail invoice={selected} onClose={() => setSelectedId(null)} /> : null}
      {selectedSupplier ? <SupplierDetail supplier={selectedSupplier} onClose={() => setSelectedSupplierId(null)} /> : null}
    </div>
  );
}

function SupplierDetail({ supplier, onClose }: { supplier: Supplier; onClose: () => void }) {
  const supplierInvoices = invoices.filter((invoice) => invoice.supplier === supplier.name);

  return (
    <div className="relative">
      <DetailShell label={`Supplier ${supplier.name}`} onClose={onClose}>
        <div className="mt-4 flex flex-wrap items-start justify-between gap-4">
          <div>
            <h3 className="font-display text-xl tracking-tight text-slate-900">{supplier.name}</h3>
            <p className="mt-1 text-sm text-slate-500">{supplier.terms} · {supplier.ordering}</p>
          </div>
        </div>

        <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Field label="Contact" value={supplier.contact} />
          <Field label="Invoices" value={`${supplier.invoices}`} />
          <Field label="Spend" value={money(supplier.spend)} />
          <Field label="On time" value={`${supplier.onTime}%`} />
        </div>

        <Panel title="Invoices" contentClassName="overflow-x-auto">
          <table className="w-full min-w-[640px] table-fixed text-sm">
            <thead className="bg-slate-50 text-left text-xs text-slate-500">
              <tr>
                <th className="border-b border-slate-100 py-3 pl-4 pr-3 font-medium">Invoice</th>
                <th className="border-b border-slate-100 py-3 pr-3 font-medium">Date</th>
                <th className="border-b border-slate-100 py-3 pr-3 text-right font-medium">Amount</th>
                <th className="border-b border-slate-100 py-3 pr-4 font-medium">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {supplierInvoices.map((invoice) => (
                <tr key={invoice.id}>
                  <td className="py-2.5 pl-4 pr-3 font-medium text-slate-900">{invoice.number}</td>
                  <td className="py-2.5 pr-3 text-slate-500">{invoice.date}</td>
                  <td className="py-2.5 pr-3 text-right tabular-nums text-slate-900">{money(invoice.total, 2)}</td>
                  <td className="py-2.5 pr-4"><StatusChip label={invoice.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </Panel>
      </DetailShell>
    </div>
  );
}

function InvoiceDetail({ invoice, onClose }: { invoice: Invoice; onClose: () => void }) {
  return (
    <div className="relative">
      <DetailShell label={`Invoice ${invoice.number}`} onClose={onClose}>
        <div className="mt-4 flex flex-wrap items-start justify-between gap-4">
          <div>
            <h3 className="font-display text-xl tracking-tight text-slate-900">Invoice {invoice.number}</h3>
            <p className="mt-1 text-sm text-slate-500">{invoice.supplier}</p>
          </div>
          <div className="flex items-center gap-2">
            <StatusChip label={invoice.status} />
            <AccountingButton variant="primary"><Check className="size-3.5" />Approve</AccountingButton>
          </div>
        </div>

        <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-6">
          <Field label="Date" value={invoice.date} />
          <Field label="Due" value={invoice.due} />
          <Field label="Source" value={invoice.source} />
          <Field label="Purchase order" value={invoice.purchaseOrder ?? "Unmatched"} />
          <Field label="Accounting" value={invoice.accountingSystem} />
          <Field label="Extraction" value={`${invoice.extraction}%`} />
        </div>

        <div className="mt-4 overflow-hidden rounded-lg border border-slate-100">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[960px] table-fixed text-sm">
              <thead className="bg-slate-50 text-left text-xs text-slate-500">
                <tr>
                  <th className="border-b border-slate-100 py-3 pl-4 pr-3 font-medium">Supplier item</th>
                  <th className="border-b border-slate-100 py-3 pr-3 font-medium">Matched ingredient</th>
                  <th className="border-b border-slate-100 py-3 pr-3 font-medium">Match</th>
                  <th className="border-b border-slate-100 py-3 pr-3 text-right font-medium">Qty</th>
                  <th className="border-b border-slate-100 py-3 pr-3 text-right font-medium">Unit</th>
                  <th className="border-b border-slate-100 py-3 pr-3 text-right font-medium">Previous</th>
                  <th className="border-b border-slate-100 py-3 pr-3 text-right font-medium">Total</th>
                  <th className="border-b border-slate-100 py-3 pr-3 font-medium">Category</th>
                  <th className="border-b border-slate-100 py-3 pr-4 font-medium">Charge</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {invoice.lines.map((line) => (
                  <tr key={line.supplierSku} className="transition-colors hover:bg-slate-50">
                    <td className="py-2.5 pl-4 pr-3 font-medium text-slate-900">{line.supplierItem}</td>
                    <td className="py-2.5 pr-3 text-slate-500">{line.ingredient ?? "Needs match"}</td>
                    <td className="w-20 py-2.5 pr-3"><Progress value={line.confidence} tone={line.confidence >= 90 ? "emerald" : "amber"} /></td>
                    <td className="py-2.5 pr-3 text-right tabular-nums">{line.quantity} {line.unit}</td>
                    <td className="py-2.5 pr-3 text-right tabular-nums">{money(line.unitPrice, 2)}</td>
                    <td className="py-2.5 pr-3 text-right tabular-nums text-slate-500">{money(line.previousUnitPrice, 2)}</td>
                    <td className="py-2.5 pr-3 text-right font-semibold tabular-nums">{money(line.total, 2)}</td>
                    <td className="py-2.5 pr-3 text-slate-500">{line.category}</td>
                    <td className="py-2.5 pr-4 text-slate-500">{line.charge}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="mt-4 grid gap-3 lg:grid-cols-3">
          <Panel title="Totals" contentClassName="space-y-2 p-4">
            {[["Subtotal", money(invoice.subtotal, 2)], ["Tax", money(invoice.tax, 2)], ["Delivery", money(invoice.delivery, 2)], ["Total", money(invoice.total, 2)]].map(([label, value]) => (
              <div key={label} className={label === "Total" ? "flex justify-between border-t border-slate-100 pt-2 font-semibold text-slate-900" : "flex justify-between text-slate-600"}>
                <span>{label}</span><span className="tabular-nums">{value}</span>
              </div>
            ))}
          </Panel>
          <Panel title="Accounting categories" contentClassName="space-y-2.5 p-4">
            {invoice.categorySummary.map((category) => (
              <div key={category.category}>
                <div className="flex justify-between text-sm"><span className="text-slate-600">{category.category}</span><span className="tabular-nums">{money(category.amount, 2)}</span></div>
                <div className="mt-1.5"><Progress value={(category.amount / invoice.total) * 100} /></div>
              </div>
            ))}
          </Panel>
          <Panel title="Price history" contentClassName="space-y-3 p-4">
            {invoice.lines.filter((line) => line.ingredient).map((line) => (
              <div key={line.supplierSku} className="flex items-center justify-between gap-3">
                <div className="min-w-0"><p className="truncate text-sm text-slate-900">{line.ingredient}</p><p className="text-[11px] text-slate-500">{line.priceHistory.map((entry) => `${entry.date} ${money(entry.unitPrice, 2)}`).join(" · ")}</p></div>
                <MiniBars values={line.priceHistory.map((entry) => entry.unitPrice)} />
              </div>
            ))}
          </Panel>
        </div>
      </DetailShell>
    </div>
  );
}

