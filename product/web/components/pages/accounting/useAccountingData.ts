"use client";

import { useEffect, useState } from "react";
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
};

type ApiInvoice = ApiInvoiceBase;

type ApiInvoiceDetail = {
  invoice: ApiInvoiceBase;
  lines: ApiInvoiceLine[];
  supplier?: { id: number; name: string; email?: string | null; phone?: string | null };
  paid_amount?: number;
};

type ApiSupplier = {
  id: number;
  name: string;
  email: string | null;
  phone: string | null;
  active: boolean;
};

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

function mapStatus(raw: string): Invoice["status"] {
  if (raw === "Needs review") return "Needs review";
  if (raw === "approved") return "Approved";
  if (raw === "Published") return "Published";
  return "Paid";
}

function mapInvoice(raw: ApiInvoice, lines: ApiInvoiceLine[]): Invoice {
  const invoiceLines: InvoiceLine[] = lines.map((line) => ({
    supplierSku: `ITEM-${line.item_id}`,
    supplierItem: line.item_name ?? `Item ${line.item_id}`,
    ingredient: line.item_name ?? null,
    confidence: 100,
    quantity: line.quantity,
    unit: "ea",
    unitPrice: line.unit_cost,
    previousUnitPrice: line.unit_cost,
    total: line.line_total,
    category: "Uncategorized",
    charge: "Goods",
    priceHistory: [{ date: "Current", unitPrice: line.unit_cost }],
  }));

  return {
    id: String(raw.id ?? raw.invoice_number ?? Math.random()),
    number: raw.invoice_number,
    supplier: raw.supplier_name ?? "Unknown",
    date: raw.invoice_date,
    due: raw.due_date ?? "—",
    source: "PDF",
    status: mapStatus(raw.status),
    extraction: 100,
    purchaseOrder: null,
    accountingSystem: "—",
    subtotal: raw.subtotal,
    tax: raw.tax,
    delivery: 0,
    total: raw.total,
    categorySummary: [],
    lines: invoiceLines,
  };
}

function mapSupplier(raw: ApiSupplier): Supplier {
  return {
    id: String(raw.id ?? raw.name ?? Math.random()),
    name: raw.name,
    terms: "—",
    contact: raw.email ?? raw.phone ?? "—",
    ordering: "Email",
    invoices: 0,
    spend: 0,
    onTime: 0,
    priceIncreases: 0,
  };
}

export function useAccountingData(restaurantId: number = 1) {
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const [rawInvoices, rawSuppliers] = await Promise.all([
          apiGet<ApiInvoice[]>(`/accounting/invoices?restaurant_id=${restaurantId}`),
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
            mapInvoice(detail.invoice, detail.lines ?? []),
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
  }, [restaurantId]);

  return { invoices, suppliers, loading, error };
}
