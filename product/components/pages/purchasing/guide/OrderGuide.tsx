"use client";

import { useMemo, useState } from "react";
import { DataTable, TBody, Td, Th, THead } from "../../../shared/ui";
import { orderGuide, suggestedQty } from "../data";

export default function OrderGuide() {
  const [vendorFilter, setVendorFilter] = useState("All");

  const vendors = useMemo(() => [...new Set(orderGuide.map((item) => item.vendor))], []);
  const items = useMemo(
    () => (vendorFilter === "All" ? orderGuide : orderGuide.filter((item) => item.vendor === vendorFilter)),
    [vendorFilter]
  );

  return (
    <div className="space-y-5">
      <div className="rounded-2xl bg-slate-50 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3 px-1 pb-3">
          <div className="text-xs font-bold text-slate-800">Vendor order guides</div>
          <select
            value={vendorFilter}
            onChange={(event) => setVendorFilter(event.target.value)}
            className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-700 outline-none focus:border-slate-400"
          >
            <option value="All">All vendors</option>
            {vendors.map((vendor) => (
              <option key={vendor} value={vendor}>{vendor}</option>
            ))}
          </select>
        </div>

        <div className="overflow-hidden rounded-xl bg-white">
          <DataTable>
            <THead>
              <Th>Item</Th>
              <Th>Category</Th>
              <Th>Location</Th>
              <Th align="right">Par level</Th>
              <Th align="right">On hand</Th>
              <Th align="right">Last price</Th>
            </THead>
            <TBody>
              {items.map((item) => (
                <tr key={item.id}>
                  <Td className="font-semibold text-slate-900">{item.name}</Td>
                  <Td>{item.category}</Td>
                  <Td>{item.location}</Td>
                  <Td align="right">{item.parLevel} {item.unit}</Td>
                  <Td align="right">
                    <span className={suggestedQty(item) > 0 ? "font-semibold text-amber-600" : "font-semibold text-emerald-600"}>
                      {item.onHand} {item.unit}
                    </span>
                  </Td>
                  <Td align="right" className="font-semibold text-slate-900">${item.lastPrice.toFixed(2)}</Td>
                </tr>
              ))}
            </TBody>
          </DataTable>
        </div>
      </div>
    </div>
  );
}
