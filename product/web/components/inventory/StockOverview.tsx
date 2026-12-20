"use client";

import { useEffect, useState } from "react";

import { apiGet } from "@/lib/api";

type StockItem = {
  id: number;
  name: string;
  category: string;
  location: string;
  quantity: number;
  unit: string;
  unit_cost: number;
  par_level: number;
  par_unit: string;
};

const money = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
});

export default function StockOverview() {
  const [items, setItems] = useState<StockItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    apiGet<StockItem[]>("/inventory/stock-items")
      .then((data) => {
        if (!cancelled) setItems(data);
      })
      .catch(() => {
        if (!cancelled) setError("Could not load stock items.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  if (loading) {
    return <p className="px-1 py-6 text-sm text-app-muted">Loading stock…</p>;
  }

  if (error) {
    return <p className="px-1 py-6 text-sm text-app-muted">{error}</p>;
  }

  if (items.length === 0) {
    return <p className="px-1 py-6 text-sm text-app-muted">No stock items yet.</p>;
  }

  return (
    <ul className="space-y-1">
      {items.map((item) => {
        const belowPar = item.par_level > 0 && item.quantity < item.par_level;
        return (
          <li
            className="flex items-center gap-3 rounded-lg px-2 py-2.5 transition-colors hover:bg-app-hover"
            key={item.id}
          >
            <div className="min-w-0 flex-1">
              <p className="truncate font-display text-sm font-medium text-app-fg">
                {item.name}
              </p>
              <p className="truncate text-xs text-app-muted">
                {item.category} · {item.location}
              </p>
            </div>
            <div className="shrink-0 text-right">
              <p className="text-sm font-semibold tabular-nums text-app-fg">
                {item.quantity} {item.unit}
              </p>
              <p
                className={`text-xs tabular-nums ${belowPar ? "text-app-danger" : "text-app-muted"}`}
              >
                par {item.par_level} · {money.format(item.quantity * item.unit_cost)}
              </p>
            </div>
          </li>
        );
      })}
    </ul>
  );
}
