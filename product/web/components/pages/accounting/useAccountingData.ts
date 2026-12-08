"use client";

import { useCallback, useEffect, useState } from "react";
import { apiGet } from "../../../lib/api";
import type { Invoice, InvoiceLine, Supplier } from "./data";

type ApiInvoiceLine = {
  id: number;
  invoice_id: number;
  item_id: number;
  quantity: number;
  unit_cost: number;
  line_total: number;
  item_name: string | null;
  category: string | null;
  unit: string | null;
  previous_unit_cost: number | null;
};

type ApiInvoiceBase = {
  id: number;
  restaurant_id: number;
  supplier_id: number;
  invoice_number: string;
  status: string;
  invoice_date: string;
  due_date: string | null;
  subtotal: number;
  tax: number;
  total: number;
  supplier_name: string | null;
  purchase_order_id: number | null;
  purchase_order_number: string | null;
  notes: string | null;
};

type ApiInvoice = ApiInvoiceBase;

type ApiInvoiceDetail = {
  invoice: ApiInvoiceBase;
  lines: ApiInvoiceLine[];
  supplier?: { id: number; name: string; email?: string | null; phone?: string | null };
  paid_amount?: number;
  document?: {
    filename: string | null;
    content_type: string | null;
    classification: string | null;
    classification_confidence: number | null;
  } | null;
};

type ApiSupplier = {
  id: number;
  name: string;
  email: string | null;
  phone: string | null;
  active: boolean;
  invoice_count: number;
  total_spend: number;
  on_time_rate: number | null;
  price_increase_count: number | null;
};

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

function mapStatus(raw: string): Invoice["status"] {
  if (raw === "received") return "Needs review";
  if (raw === "Needs review") return "Needs review";
  if (raw === "approved") return "Approved";
  if (raw === "Published") return "Published";
  return "Paid";
}

function mapInvoice(raw: ApiInvoice, lines: ApiInvoiceLine[], detail?: ApiInvoiceDetail): Invoice {
  const invoiceLines: InvoiceLine[] = lines.map((line) => ({
    supplierSku: `ITEM-${line.item_id}`,
    supplierItem: line.item_name ?? `Item ${line.item_id}`,
    ingredient: line.item_name ?? null,
    quantity: line.quantity,
    unit: line.unit ?? "ea",
    unitPrice: line.unit_cost,
    previousUnitPrice: line.previous_unit_cost,
    total: line.line_total,
    category: line.category ?? "—",
    charge: "Goods",
    priceHistory: [{ date: "Current", unitPrice: line.unit_cost }],
  }));
  const categorySummary = Object.entries(
    invoiceLines.reduce<Record<string, number>>((groups, line) => {
      const category = line.category;
      groups[category] = (groups[category] ?? 0) + line.total;
      return groups;
    }, {})
  ).map(([category, amount]) => ({ category, amount }));

  return {
    id: String(raw.id ?? raw.invoice_number ?? Math.random()),
    number: raw.invoice_number,
    supplier: raw.supplier_name ?? "Unknown",
    date: raw.invoice_date,
    due: raw.due_date ?? "—",
    source: detail?.document?.content_type?.includes("pdf") ? "PDF" : detail?.document ? "Integration" : "—",
    status: mapStatus(raw.status),
    extraction: detail?.document?.classification_confidence == null ? null : detail.document.classification_confidence * 100,
    purchaseOrder: raw.purchase_order_number ?? (raw.purchase_order_id ? `PO-${raw.purchase_order_id}` : null),
    accountingSystem: "—",
    notes: raw.notes,
    subtotal: raw.subtotal,
    tax: raw.tax,
    delivery: 0,
    total: raw.total,
    paidAmount: detail?.paid_amount ?? 0,
    categorySummary,
    lines: invoiceLines,
  };
}

function mapSupplier(raw: ApiSupplier): Supplier {
  return {
    id: String(raw.id ?? raw.name ?? Math.random()),
    name: raw.name,
    terms: "—",
    contact: raw.email ?? raw.phone ?? "—",
    ordering: raw.email ? "Email" : "—",
    invoices: raw.invoice_count,
    spend: Number(raw.total_spend),
    onTime: raw.on_time_rate,
    priceIncreases: raw.price_increase_count,
  };
}

export function useAccountingData() {
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [refreshToken, setRefreshToken] = useState(0);

  const refresh = useCallback(() => {
    setRefreshToken((current) => current + 1);
  }, []);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const [rawInvoices, rawSuppliers] = await Promise.all([
          apiGet<ApiInvoice[]>("/accounting/invoices"),
          apiGet<ApiSupplier[]>(`/accounting/suppliers`),
        ]);
        if (cancelled) return;

        const invoiceDetails = await Promise.all(
          rawInvoices.map((inv) =>
            apiGet<ApiInvoiceDetail>(
              `/accounting/invoices/${inv.id}`,
            ).catch(() => ({ invoice: inv, lines: [] })),
          ),
        );
        if (cancelled) return;

        setInvoices(
          invoiceDetails.map((detail) =>
            mapInvoice(detail.invoice, detail.lines ?? [], detail),
          ),
        );
        setSuppliers(rawSuppliers.map(mapSupplier));
      } catch (caught) {
        if (!cancelled) {
          setError(caught instanceof Error ? caught.message : "Failed to load data.");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    void load();
    return () => { cancelled = true; };
  }, [refreshToken]);

  return { invoices, suppliers, loading, error, refresh };
}
