"use client";

import { useMemo, useState } from "react";
import { AlertTriangle, ArrowDownRight, ArrowUpRight, PackageCheck } from "lucide-react";
import { PageHeader, StatusBadge, type Tone } from "../../shared/ui";
import { Metric, MultiSelectFilter, Panel, RatioBar } from "./controls";
import {
  countSheets,
  inventoryOutlets,
  money,
  signedMoney,
  stockCategories,
  stockItems,
  stockLocations,
  valuePeriods,
} from "./data";

type HubTab = "Stock" | "Counts" | "Value";

const tabs: HubTab[] = ["Stock", "Counts", "Value"];

export default function StockPage() {
  const [tab, setTab] = useState<HubTab>("Stock");
  const [outlets, setOutlets] = useState<string[]>(["All outlets", ...inventoryOutlets]);
  const [categories, setCategories] = useState<string[]>(["All categories", ...stockCategories]);
  const [locations, setLocations] = useState<string[]>(["All locations", ...stockLocations]);
  const [search, setSearch] = useState("");
  const [counts, setCounts] = useState<Record<string, number>>({});
  const [sheetCategories, setSheetCategories] = useState<string[]>(["Protein", "Seafood", "Produce"]);

  const visible = useMemo(() => {
    const query = search.trim().toLowerCase();
    return stockItems.filter((item) => {
      const outletMatch = outlets.includes("All outlets") || outlets.includes(item.outlet);
      const categoryMatch = categories.includes("All categories") || categories.includes(item.category);
      const locationMatch = locations.includes("All locations") || locations.includes(item.location);
      const searchMatch = !query || `${item.name} ${item.supplier} ${item.costSource}`.toLowerCase().includes(query);
      return outletMatch && categoryMatch && locationMatch && searchMatch;
    });
  }, [categories, locations, outlets, search]);

  const visibleValue = visible.reduce((sum, item) => sum + item.quantity * item.unitCost, 0);
  const belowPar = visible.filter((item) => item.quantity < item.par);
  const varianceCost = visible.reduce((sum, item) => sum + (item.actualUsage - item.theoreticalUsage) * item.unitCost, 0);
  const priceRisk = [...visible].sort((a, b) => b.priceChange - a.priceChange).slice(0, 5);
  const openSheet = countSheets.find((sheet) => sheet.status === "Open");
  const history = countSheets.filter((sheet) => sheet.status === "Complete");
  const latest = valuePeriods[valuePeriods.length - 1];

  const updateCount = (id: string, value: string) => {
    const parsed = value === "" ? Number.NaN : Number(value);
    setCounts((current) => ({ ...current, [id]: parsed }));
  };

  const toggleSheetCategory = (value: string) =>
    setSheetCategories((current) => (current.includes(value) ? current.filter((item) => item !== value) : [...current, value]));

  const customSheet = stockItems
    .filter((item) => (outlets.includes("All outlets") || outlets.includes(item.outlet)) && sheetCategories.includes(item.category))
    .slice(0, 10);


  return (
    <div className="space-y-5">
      <div className="flex items-baseline gap-3 sm:gap-4">
        {tabs.map((option) => (
          <button
            key={option}
            type="button"
            onClick={() => setTab(option)}
            aria-pressed={tab === option}
            className={`font-display tracking-tight outline-none transition-colors focus-visible:ring-2 focus-visible:ring-emerald-500/50 rounded ${tab === option ? "text-xl text-slate-900 font-bold sm:text-2xl" : "text-xl text-slate-300 font-bold hover:text-slate-500 sm:text-2xl"}`}
          >
            {option}
          </button>
        ))}
      </div>

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Metric label="On-hand value" value={money(visibleValue)} detail={`${visible.length} items`} />
        <Metric label="Below par" value={String(belowPar.length)} detail="Order now" tone={belowPar.length ? "amber" : "emerald"} />
        <Metric label="Usage variance" value={signedMoney(varianceCost)} detail="Actual vs theoretical" tone={varianceCost >= 0 ? "rose" : "emerald"} />
        <Metric label="Open count" value={openSheet?.id ?? "None"} detail={openSheet?.location ?? "All counted"} tone="sky" />
      </div>

      {tab === "Stock" ? (
        <>
          <Panel title="Controls">
            <div className="grid gap-3 lg:grid-cols-[minmax(180px,1fr)_auto]">
              <label className="flex h-10 min-w-0 items-center gap-2 rounded-lg border border-slate-200 bg-surface px-3">
                <span className="sr-only">Search stock</span>
                <input
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                  placeholder="Item, supplier, invoice"
                  className="min-w-0 flex-1 bg-transparent text-sm text-slate-900 outline-none placeholder:text-slate-400"
                />
              </label>
              <MultiSelectFilter
                columns={[
                  { label: "Outlet", allLabel: "All outlets", options: [...inventoryOutlets], selected: outlets, onChange: setOutlets },
                  { label: "Category", allLabel: "All categories", options: [...stockCategories], selected: categories, onChange: setCategories },
                  { label: "Location", allLabel: "All locations", options: [...stockLocations], selected: locations, onChange: setLocations },
                ]}
              />
            </div>
          </Panel>

          <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_320px]">
            <Panel title="Stock on hand">
              <div className="-mx-4 overflow-x-auto px-4">
                <table className="w-full min-w-[900px] text-left text-[12px]">
                  <thead className="text-slate-500">
                    <tr className="border-b border-slate-100">
                      <th className="pb-2 pr-3 font-medium">Item</th>
                      <th className="pb-2 pr-3 font-medium">Outlet / location</th>
                      <th className="pb-2 pr-3 font-medium">Par status</th>
                      <th className="pb-2 pr-3 text-right font-medium">Order</th>
                      <th className="pb-2 pr-3 text-right font-medium">Cost</th>
                      <th className="pb-2 pr-3 text-right font-medium">Value</th>
                      <th className="pb-2 pr-3 font-medium">Conversion</th>
                      <th className="pb-2 font-medium">Source</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {visible.map((item) => {
                      const parRatio = (item.quantity / item.par) * 100;
                      const tone: Tone = parRatio < 50 ? "rose" : parRatio < 100 ? "amber" : "emerald";
                      const order = Math.max(0, item.target - item.quantity);
                      return (
                        <tr key={item.id} className="align-middle">
                          <td className="max-w-[180px] truncate py-2.5 pr-3 font-semibold text-slate-900">{item.name}</td>
                          <td className="py-2.5 pr-3 text-slate-600">{item.outlet} · {item.location}</td>
                          <td className="py-2.5 pr-3">
                            <RatioBar value={parRatio} tone={tone} label={`${item.name} par status`} />
                          </td>
                          <td className="py-2.5 pr-3 text-right tabular-nums text-slate-900">{order ? `${order} ${item.unit}` : "—"}</td>
                          <td className="py-2.5 pr-3 text-right tabular-nums text-slate-600">{money(item.unitCost, 2)}</td>
                          <td className="py-2.5 pr-3 text-right font-semibold tabular-nums text-slate-900">{money(item.quantity * item.unitCost)}</td>
                          <td className="py-2.5 pr-3 text-[11px] text-slate-400">{item.conversion}</td>
                          <td className="py-2.5">
                            <div className="flex items-center gap-1.5">
                              <span className="truncate text-[11px] text-slate-500">{item.costSource}</span>
                              {item.priceChange !== 0 ? (
                                item.priceChange > 0 ? <ArrowUpRight className="h-3 w-3 shrink-0 text-rose-500" aria-label={`Price up ${item.priceChange}%`} /> : <ArrowDownRight className="h-3 w-3 shrink-0 text-emerald-500" aria-label={`Price down ${Math.abs(item.priceChange)}%`} />
                              ) : null}
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </Panel>

            <div className="grid min-w-0 gap-4">
              <Panel title="Order and variance">
                <ul className="space-y-2">
                  {belowPar.slice(0, 5).map((item) => (
                    <li key={item.id} className="flex min-w-0 items-center justify-between gap-3 rounded-lg bg-slate-50 px-3 py-2">
                      <div className="min-w-0">
                        <div className="truncate text-xs font-semibold text-slate-900">{item.name}</div>
                        <div className="truncate text-[11px] text-slate-500">{item.supplier} · {item.outlet}</div>
                      </div>
                      <div className="shrink-0 text-right">
                        <div className="text-xs font-bold tabular-nums text-amber-700">{Math.ceil(item.target - item.quantity)} {item.unit}</div>
                        <div className="text-[11px] tabular-nums text-slate-500">{money(item.unitCost * (item.target - item.quantity))}</div>
                      </div>
                    </li>
                  ))}
                </ul>
              </Panel>
              <Panel title="Waste and usage">
                <ul className="space-y-2">
                  {[...visible].sort((a, b) => (b.actualUsage - b.theoreticalUsage) - (a.actualUsage - a.theoreticalUsage)).slice(0, 4).map((item) => {
                    const gap = item.actualUsage - item.theoreticalUsage;
                    return (
                      <li key={item.id} className="flex min-w-0 items-center justify-between gap-3">
                        <div className="min-w-0 truncate text-xs font-medium text-slate-700">{item.name}</div>
                        <div className="flex shrink-0 items-center gap-2">
                          <span className="text-[11px] tabular-nums text-slate-500">{gap > 0 ? "+" : ""}{gap} {item.unit}</span>
                          <StatusBadge label={gap > 0 ? "Leak risk" : "On target"} tone={gap > 0 ? "rose" : "emerald"} />
                        </div>
                      </li>
                    );
                  })}
                </ul>
              </Panel>
              <Panel title="Cost and POS">
                <ul className="space-y-2">
                  {priceRisk.map((item) => (
                    <li key={item.id} className="flex min-w-0 items-center justify-between gap-3">
                      <span className="min-w-0 truncate text-xs font-medium text-slate-700">{item.name}</span>
                      <span className={`shrink-0 text-[11px] font-semibold tabular-nums ${item.priceChange >= 0 ? "text-rose-600" : "text-emerald-600"}`}>{item.priceChange > 0 ? "+" : ""}{item.priceChange}%</span>
                    </li>
                  ))}
                </ul>
                <div className="mt-3 flex items-center gap-2 border-t border-slate-100 pt-3 text-[11px] font-medium text-slate-500">
                  <PackageCheck className="h-3.5 w-3.5 shrink-0 text-emerald-500" />
                  {visible.filter((item) => item.posConnected).length}/{visible.length} POS-linked
                </div>
              </Panel>
            </div>
          </div>
        </>
      ) : null}

      {tab === "Counts" ? (
        <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_360px]">
          <Panel title="Custom count sheet">
            <div className="flex flex-wrap gap-2 pb-3">
              {stockCategories.map((option) => {
                const active = sheetCategories.includes(option);
                return (
                  <button
                    key={option}
                    type="button"
                    onClick={() => toggleSheetCategory(option)}
                    aria-pressed={active}
                    className={`rounded-full px-3 py-1.5 text-[11px] font-semibold outline-none transition-colors hover:bg-slate-50 focus-visible:ring-2 focus-visible:ring-emerald-500/50 ${active ? "bg-slate-900 text-white hover:bg-slate-900" : "border border-slate-200 bg-surface text-slate-600"}`}
                  >
                    {option}
                  </button>
                );
              })}
            </div>
            <div className="-mx-4 overflow-x-auto px-4">
              <table className="w-full min-w-[620px] text-left text-[12px]">
                <thead className="text-slate-500">
                  <tr className="border-b border-slate-100">
                    <th className="pb-2 pr-3 font-medium">Item</th>
                    <th className="pb-2 pr-3 text-right font-medium">Expected</th>
                    <th className="pb-2 pr-3 font-medium">Counted</th>
                    <th className="pb-2 pr-3 text-right font-medium">Variance</th>
                    <th className="pb-2 font-medium">Flag</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {customSheet.map((item) => {
                    const counted = counts[item.id];
                    const hasCount = typeof counted === "number" && !Number.isNaN(counted);
                    const difference = hasCount ? counted - item.quantity : null;
                    const significant = difference !== null && Math.abs(difference) / item.quantity > 0.1;
                    return (
                      <tr key={item.id}>
                        <td className="py-2.5 pr-3 font-medium text-slate-900">{item.name}</td>
                        <td className="py-2.5 pr-3 text-right tabular-nums text-slate-600">{item.quantity} {item.unit}</td>
                        <td className="py-2.5 pr-3">
                          <input
                            type="number"
                            step="0.01"
                            value={Number.isNaN(counted) ? "" : counted ?? ""}
                            onChange={(event) => updateCount(item.id, event.target.value)}
                            className="h-9 w-24 rounded-lg border border-slate-200 bg-white px-2 text-right text-xs tabular-nums outline-none transition-colors focus-visible:border-emerald-500 focus-visible:ring-2 focus-visible:ring-emerald-500/40"
                          />
                        </td>
                        <td className={`py-2.5 pr-3 text-right font-semibold tabular-nums ${difference === null ? "text-slate-300" : difference >= 0 ? "text-emerald-600" : "text-rose-600"}`}>{difference === null ? "—" : `${difference > 0 ? "+" : ""}${difference} ${item.unit}`}</td>
                        <td className="py-2.5">{hasCount ? <StatusBadge label={significant ? "Review" : "OK"} tone={significant ? "amber" : "emerald"} /> : <StatusBadge label="Pending" tone="slate" />}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </Panel>

          <Panel title="Count history">
            <ul className="space-y-3">
              {history.map((sheet) => (
                <li key={sheet.id} className="rounded-lg border border-slate-100 p-3">
                  <div className="flex items-center justify-between gap-2">
                    <div className="min-w-0 text-xs font-bold text-slate-900">{sheet.location}</div>
                    <StatusBadge label={sheet.status} tone="emerald" />
                  </div>
                  <div className="mt-1 flex items-center justify-between gap-2 text-[11px] text-slate-500">
                    <span>{sheet.date} · {sheet.id}</span>
                    <span className="font-semibold tabular-nums text-rose-600">{signedMoney(sheet.varianceCost ?? 0, 2)}</span>
                  </div>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {sheet.items.filter((item) => item.wasteReason).map((item) => (
                      <span key={item.id} className="rounded bg-slate-100 px-2 py-1 text-[10px] font-medium text-slate-600">{item.name}: {item.wasteReason}</span>
                    ))}
                  </div>
                </li>
              ))}
            </ul>
          </Panel>
        </div>
      ) : null}

      {tab === "Value" ? (
        <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_360px]">
          <Panel title="Opening, closing and flow">
            <div className="-mx-4 overflow-x-auto px-4">
              <table className="w-full min-w-[640px] text-left text-[12px]">
                <thead className="text-slate-500">
                  <tr className="border-b border-slate-100">
                    <th className="pb-2 pr-3 font-medium">Period</th>
                    <th className="pb-2 pr-3 text-right font-medium">Opening</th>
                    <th className="pb-2 pr-3 text-right font-medium">Purchased</th>
                    <th className="pb-2 pr-3 text-right font-medium">Used</th>
                    <th className="pb-2 pr-3 text-right font-medium">Closing</th>
                    <th className="pb-2 text-right font-medium">Change</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {valuePeriods.map((period) => (
                    <tr key={period.label}>
                      <td className="py-2.5 pr-3 font-medium text-slate-900">{period.label}</td>
                      <td className="py-2.5 pr-3 text-right tabular-nums text-slate-600">{money(period.opening)}</td>
                      <td className="py-2.5 pr-3 text-right tabular-nums text-slate-600">{money(period.purchased)}</td>
                      <td className="py-2.5 pr-3 text-right tabular-nums text-slate-600">{money(period.used)}</td>
                      <td className="py-2.5 pr-3 text-right font-semibold tabular-nums text-slate-900">{money(period.closing)}</td>
                      <td className={`py-2.5 text-right font-semibold tabular-nums ${period.variance >= 0 ? "text-emerald-600" : "text-rose-600"}`}>{signedMoney(period.variance)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>
          <div className="grid gap-4">
            <Panel title="Stock flow">
              <div className="grid grid-cols-2 gap-3 text-center">
                <div className="rounded-lg bg-slate-50 p-3">
                  <div className="text-[11px] text-slate-500">Purchased</div>
                  <div className="text-base font-bold text-slate-900">{money(latest.purchased)}</div>
                </div>
                <div className="rounded-lg bg-slate-50 p-3">
                  <div className="text-[11px] text-slate-500">Used</div>
                  <div className="text-base font-bold text-slate-900">{money(latest.used)}</div>
                </div>
              </div>
            </Panel>
            <Panel title="Remaining value">
              <ul className="space-y-2">
                {[...visible].sort((a, b) => b.quantity * b.unitCost - a.quantity * a.unitCost).slice(0, 5).map((item) => (
                  <li key={item.id} className="flex items-center justify-between gap-3">
                    <span className="min-w-0 truncate text-xs font-medium text-slate-700">{item.name}</span>
                    <span className="shrink-0 text-[11px] font-semibold tabular-nums text-slate-900">{money(item.quantity * item.unitCost)}</span>
                  </li>
                ))}
              </ul>
            </Panel>
            <Panel title="Usage reports">
              <div className="flex items-center gap-2 text-[11px] font-medium text-rose-600">
                <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                {signedMoney(varianceCost)} actual vs theoretical
              </div>
            </Panel>
          </div>
        </div>
      ) : null}
    </div>
  );
}
